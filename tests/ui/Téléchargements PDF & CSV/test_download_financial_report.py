from datetime import datetime, timedelta
from io import BytesIO
from re import compile

from django.conf import settings
from django.utils import timezone
from pathlib import Path
from playwright.sync_api import Page, expect
from pypdf import PdfReader


download_dir = Path(__file__).parent


def login(page: Page, username: str) -> None:
    page.goto("/login/")
    page.get_by_label("Nom d'utilisateur").fill(username)
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/$"))
    expect(
        page.get_by_role("heading", name="Tableau de bord", exact=True)
    ).to_be_visible()


def open_menu_link(page: Page, name: str) -> None:
    page.get_by_role("button", name="Menu").or_(
        page.locator("summary", has_text="Menu")
    ).click()
    link = page.get_by_role("link", name=name, exact=True)
    expect(link).to_be_visible()
    link.click()


def test_download_financial_report(page: Page) -> None:
    login(page, "ui_admin")

    # Naviguer vers Finances depuis le menu, puis sélectionner les filtres.
    open_menu_link(page, "Finances")
    expect(page).to_have_url(compile(r"^https?://[^/]+/finances/$"))
    expect(page.get_by_role("heading", name="Finances", exact=True)).to_be_visible()

    page.locator("#finance-start").fill("2026-12-01")
    page.locator("#finance-end").fill("2026-12-31")

    agency_select = page.locator("#finance-agency")
    expect(agency_select).to_be_visible()
    agency_select.select_option(label="UI Test - Lyon")
    expect(agency_select.locator("option:checked")).to_have_text("UI Test - Lyon")

    expect(page.locator("#finance-start")).to_have_value("2026-12-01")
    expect(page.locator("#finance-end")).to_have_value("2026-12-31")

    # Déclencher le téléchargement après avoir mémorisé la plage locale.
    download_started_at = timezone.localtime()
    with (
        page.expect_response(
            compile(r".*/finances/\?.*format=pdf.*$")
        ) as response_info,
        page.expect_download() as download_info,
    ):
        page.get_by_role(
            "button", name="Télécharger le rapport PDF", exact=True
        ).click()
    download_finished_at = timezone.localtime()

    download = download_info.value
    response = response_info.value
    expected_filename = (
        f"rapport-financier-{timezone.localdate():%Y-%m-%d}-ui-test-lyon.pdf"
    )
    downloaded_file = download_dir / download.suggested_filename

    # 1. Vérifier le nom suggéré et l'emplacement du fichier.
    assert download.suggested_filename == expected_filename, (
        f"Nom inattendu : {download.suggested_filename!r}; "
        f"nom attendu : {expected_filename!r}"
    )
    download.save_as(downloaded_file)
    assert downloaded_file.parent == download_dir

    # 2. Vérifier l'extension PDF et le type MIME HTTP.
    assert downloaded_file.suffix.lower() == ".pdf"
    assert response.headers["content-type"].startswith("application/pdf")

    # 3. Vérifier que le fichier existe, n'est pas vide et possède une signature PDF.
    pdf_bytes = downloaded_file.read_bytes()
    assert downloaded_file.is_file()
    assert len(pdf_bytes) > 0
    assert pdf_bytes.startswith(b"%PDF-")
    assert pdf_bytes.rstrip().endswith(b"%%EOF")

    # 4. Extraire le contenu textuel du rapport.
    reader = PdfReader(BytesIO(pdf_bytes))
    pdf_text = "\n".join(
        extracted_text or ""
        for extracted_text in (
            pdf_page.extract_text() for pdf_page in reader.pages
        )
    )

    # 5. Vérifier le titre PDF et les textes du titre principal.
    assert reader.metadata is not None
    assert reader.metadata.title == "Rapport financier RentTech"
    assert "Rapport financier RentTech" in pdf_text
    assert "UI Test - Lyon" in pdf_text

    # 6. Vérifier la période générée à partir des filtres sélectionnés.
    assert "Période : Du 01/12/2026 au 31/12/2026" in pdf_text

    # 7. Vérifier l'agence dans l'entête du rapport.
    assert "Agence : UI Test - Lyon" in pdf_text
    assert "Agence : UI Test - Paris" not in pdf_text

    # 8. Vérifier la date/heure locale et l'utilisateur ayant généré le rapport.
    generation_line = next(
        (
            line
            for line in pdf_text.splitlines()
            if line.startswith("Généré le : ")
        ),
        None,
    )
    assert generation_line is not None
    assert generation_line.endswith("— ui_admin")

    generated_text = (
        generation_line
        .removeprefix("Généré le : ")
        .rsplit(" — ", 1)[0]
    )
    generated_at = datetime.strptime(
        generated_text,
        "%d/%m/%Y à %H:%M",
    ).replace(tzinfo=timezone.get_current_timezone())

    allowed_start = download_started_at - timedelta(minutes=1)
    allowed_end = download_finished_at + timedelta(minutes=1)
    assert allowed_start <= generated_at <= allowed_end, (
        "Date/heure du rapport hors de la plage locale du téléchargement : "
        f"{generated_at} n'est pas entre {allowed_start} et {allowed_end}"
    )