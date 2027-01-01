from evaluation.kit_fresh import insurance_title, role_conflict


def test_insurance_title_rejects_insolvency_and_bare_stem():
    assert insurance_title("Նախադեպեր 2025 — ԱՊՊԱ գործ.docx")
    assert insurance_title("ԿԱՍԿՈ պայմաններ.pdf")
    assert not insurance_title("Օրենք — ԱՊԱՀՈՎԱԳՐԱԿԱՆ ԸՆԿԵՐՈՒԹՅՈՒՆՆԵՐԻ ՍՆԱՆԿՈՒԹՅԱՆ ՄԱՍԻՆ.pdf")
    assert insurance_title("Կանոնակարգ ապահովագրության մասին.pdf")


def test_role_conflict_catches_borrower_labelled_as_the_bank():
    quote = "ավելի ցածր տոկոսադրույք՝ կրեդիտառուի համաձայնությամբ"
    assert role_conflict("Բանկը (կրեդիտառուն) պետք է համաձայնի", quote)
    assert role_conflict("Փոփոխությունը միայն բանկի համաձայնությամբ է", quote)
    assert not role_conflict("Փոփոխությունը միայն կրեդիտառուի համաձայնությամբ է", quote)
