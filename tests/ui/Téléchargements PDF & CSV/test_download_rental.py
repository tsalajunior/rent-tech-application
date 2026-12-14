from io import BytesIO
from re import compile
from django.conf import settings
from playwright.sync_api import Page, expect
from pathlib import Path
from pypdf import PdfReader

download_dir = Path(__file__).parent / "downloads"
download_dir.mkdir(exist_ok=True)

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

def test_download_file(page:Page) -> None:
    login(page, "ui_employee_a")
    expect(
    page.get_by_text("Agence de Paris (UI Test - Paris)", exact=True)).to_be_visible()
    
    open_menu_link(page, "Locations")
    expect(page).to_have_url(compile(r"^https?://[^/]+/locations/$"))

    rentals_table = page.locator('table tbody')
    expect(rentals_table).to_be_visible()

    targeted_row = rentals_table.get_by_role('row').nth(1)
    expect(targeted_row).to_be_visible()

    targeted_row.get_by_role("button", name="Actions").click()
    link = page.get_by_role("link", name="Détails du contrat", exact=True)
    expect(link).to_be_visible()
    link.click()

    expect(page).to_have_url(compile(r"^https?://[^/]+/locations/\d+/$"))
    contract_heading = page.get_by_role(
        "heading", name=compile(r"Contrat de location #\d+")
    )
    expect(contract_heading).to_be_visible()
    location_id = compile(r"Contrat de location #(\d+)").fullmatch(
        contract_heading.inner_text()
    ).group(1)
    expect(page.get_by_text("Exemple Alice", exact=True)).to_be_visible()
    expect(page.get_by_text("Statut : En cours", exact=False)).to_be_visible()

    # 1. Déclencher le téléchargement et vérifier le nom suggéré.
    with (
        page.expect_response(
            compile(r".*/locations/\d+/pdf/?$")
        ) as response_info,
        page.expect_download() as download_info,
    ):
        page.get_by_role("link", name="Générer le PDF", exact=True).click()

    download = download_info.value
    response = response_info.value
    expected_filename = f"location-{location_id}.pdf"
    downloaded_file = download_dir / download.suggested_filename

    assert download.suggested_filename == expected_filename, (
        f"Nom inattendu : {download.suggested_filename!r}; "
        f"nom attendu : {expected_filename!r}"
    )
    download.save_as(downloaded_file)

    # 2. Vérifier l'emplacement, l'extension PDF et le type MIME HTTP.
    assert downloaded_file.parent == download_dir
    assert downloaded_file.suffix.lower() == ".pdf"
    assert response.headers["content-type"].startswith("application/pdf")

    # 3. Vérifier que le fichier existe et n'est pas vide.
    pdf_bytes = downloaded_file.read_bytes()
    assert downloaded_file.is_file()
    assert len(pdf_bytes) > 0

    # 4. Vérifier la signature PDF et sa fin valide.
    assert pdf_bytes.startswith(b"%PDF-")
    assert pdf_bytes.rstrip().endswith(b"%%EOF")

    # 5. Vérifier que le contenu textuel correspond à la location attendue.
    reader = PdfReader(BytesIO(pdf_bytes))
    pdf_text = "\n".join(
        extracted_text or ""
        for extracted_text in (
            pdf_page.extract_text() for pdf_page in reader.pages
        )
    )
    assert f"Contrat de location #{location_id}" in pdf_text
    assert "Exemple Alice" in pdf_text
    assert "Agence : UI Test - Paris" in pdf_text
    assert "Agence : UI Test - Lyon" not in pdf_text
    assert "Créé par : ui_employee_a" in pdf_text

    # 6. Vérifier que le reçu ne contient pas les données d'une autre personne.
    assert "Exemple Bob" not in pdf_text
    assert "Exemple Chloe" not in pdf_text