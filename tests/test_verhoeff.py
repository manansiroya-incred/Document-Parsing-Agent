from kyc_agent.pipeline.validators import is_valid_aadhaar, verhoeff_compute_check_digit


def test_verhoeff_known_valid():
    # Generate a non-PII 12-digit number with a valid Verhoeff check digit.
    base = "23456789012"  # 11 digits, starts with 2-9
    check = verhoeff_compute_check_digit(base)
    num = base + check
    assert len(num) == 12
    assert is_valid_aadhaar(num) is True


def test_verhoeff_rejects_wrong_check_digit():
    base = "23456789012"
    check = verhoeff_compute_check_digit(base)
    bad = base + ("0" if check != "0" else "1")
    assert is_valid_aadhaar(bad) is False

