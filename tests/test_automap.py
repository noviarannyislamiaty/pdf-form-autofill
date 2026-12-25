import pytest

from pdfautofill.automap import normalise, similarity, suggest_mapping, suggestions_to_yaml

FIELDS = ["student_id", "full_name", "date_of_birth", "email", "phone", "address", "course",
          "start_date", "delivery_mode", "consent_terms", "notes"]


@pytest.mark.parametrize("raw,expected", [
    ("DOB", "date birth"), ("E-mail", "email"), ("mobileNo", "phone"), ("Student ID", "student identifier"),
    ("Street Address", "address"), ("Surname", "last name"), ("Fee (USD)", "fee"), ("Comments", "notes"),
])
def test_normalise(raw, expected):
    assert normalise(raw) == expected


@pytest.mark.parametrize("col,field", [
    ("DOB", "date_of_birth"), ("Birthdate", "date_of_birth"), ("Telephone", "phone"),
    ("Student ID", "student_id"), ("Programme", "course"), ("Remarks", "notes"), ("Start", "start_date"),
])
def test_synonym_pairs_score_high(col, field):
    assert similarity(col, field) >= 0.85


def test_unrelated_scores_low():
    assert similarity("Shoe Size", "email") < 0.5


def test_demo_columns_map_correctly(roster, enr_fields):
    sugg = {s.field: s.column for s in suggest_mapping(list(roster.columns), list(enr_fields))}
    expected = {"student_id": "Student ID", "date_of_birth": "DOB", "email": "E-mail Address",
                "phone": "Mobile No", "course": "Course", "start_date": "Start", "delivery_mode": "Mode",
                "consent_terms": "Terms Accepted", "consent_marketing": "Marketing Opt-in",
                "needs_accessibility": "Access Needs", "notes": "Notes"}
    for f, c in expected.items():
        assert sugg.get(f) == c


def test_unseen_column_names():
    cols = ["Pupil Number", "Given Name", "Family Name", "Birthday", "Contact Number", "Mail", "Class",
            "Commencement", "Format", "Agree Terms", "Remarks"]
    sugg = {s.field: s.column for s in suggest_mapping(cols, FIELDS)}
    assert sugg["date_of_birth"] == "Birthday"
    assert sugg["phone"] == "Contact Number"
    assert sugg["email"] == "Mail"
    assert sugg["course"] == "Class"
    assert sugg["notes"] == "Remarks"


def test_one_to_one():
    sugg = suggest_mapping(["Email", "Email Address", "E-mail"], ["email"])
    assert len(sugg) == 1


def test_threshold_filters():
    assert suggest_mapping(["zzz", "qqq"], FIELDS, threshold=0.6) == []


def test_empty_inputs():
    assert suggest_mapping([], FIELDS) == [] and suggest_mapping(["a"], []) == []


def test_confidence_labels():
    s = suggest_mapping(["DOB"], ["date_of_birth"])[0]
    assert s.confidence == "high" and s.score == 1.0


def test_yaml_draft_is_valid_yaml():
    import yaml
    text = suggestions_to_yaml(suggest_mapping(["DOB", "Mail"], FIELDS), "t.pdf")
    data = yaml.safe_load(text)
    assert data["fields"]["date_of_birth"]["column"] == "DOB"
