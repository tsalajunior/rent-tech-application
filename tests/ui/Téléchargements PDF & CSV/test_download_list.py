import calendar
import csv
from datetime import datetime, timedelta
from io import StringIO
from re import compile
from django.conf import settings
from playwright.sync_api import Page, expect
from pathlib import Path
from django.utils import timezone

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

def test_download_list(page:Page) -> None:
    login(page, "ui_employee_a")
    expect(
    page.get_by_text("Agence de Paris (UI Test - Paris)", exact=True)).to_be_visible()
        
    open_menu_link(page, "Équipements")
    expect(page).to_have_url(compile(r"^https?://[^/]+/equipements/$"))
    expect(page.get_by_role('heading', name="Équipements", exact=True)).to_be_visible()
    
    equipments_table = page.locator('table tbody')
    expect(equipments_table).to_be_visible()

    # 1. Déclencher le téléchargement et vérifier le nom suggéré.
    download_started_at = timezone.localtime()
    today_date = timezone.localdate()
    with (
        page.expect_response(
                compile(r".*/equipements/export.csv/?$")
            ) as response_info,
        page.expect_download() as download_info,
    ):
        page.get_by_role("link", name="Exporter CSV", exact=True).click()

    download = download_info.value
    response = response_info.value
    download_finished_at = timezone.localtime()
    expected_filename = "equipements.csv"
    downloaded_file = download_dir / download.suggested_filename

    assert download.suggested_filename == expected_filename, (
        f"Nom inattendu : {download.suggested_filename!r}; "
        f"nom attendu : {expected_filename!r}"
    )
    download.save_as(downloaded_file)

    # 2. Vérifier l'emplacement, l'extension CSV et le type MIME HTTP.
    assert downloaded_file.parent == download_dir
    assert downloaded_file.suffix.lower() == ".csv"
    assert response.headers["content-type"].startswith("text/csv")

    # 3. Vérifier que le fichier existe et n'est pas vide.
    csv_bytes = downloaded_file.read_bytes()
    assert downloaded_file.is_file()
    assert len(csv_bytes) > 0

    # 4. Lire le CSV encodé en UTF-8 avec BOM.
    csv_text = csv_bytes.decode("utf-8-sig")
    csv_rows = list(csv.reader(StringIO(csv_text)))
    assert len(csv_rows) >= 5

    # 5. Vérifier que la période correspond automatiquement au mois local en cours.
    month_start = today_date.replace(day=1)
    month_end = today_date.replace(
        day=calendar.monthrange(today_date.year, today_date.month)[1]
    )
    expected_period = (
        f"Période : Du {month_start:%d/%m/%Y} "
        f"au {month_end:%d/%m/%Y}"
    )
    assert csv_rows[0] == [expected_period]
    assert csv_rows[1] == ["Agence : UI Test - Paris"]

    # 6. Vérifier la date, l'heure locale et l'utilisateur générateur.
    generation_row = csv_rows[2][0]
    assert generation_row.startswith("Généré le : ")
    assert generation_row.endswith("— ui_employee_a")

    generated_text = generation_row.removeprefix("Généré le : ").rsplit(" — ", 1)[0]
    generated_at = datetime.strptime(
        generated_text, "%d/%m/%Y à %H:%M"
    ).replace(tzinfo=timezone.get_current_timezone())

    allowed_start = download_started_at - timedelta(minutes=1)
    allowed_end = download_finished_at + timedelta(minutes=1)
    assert allowed_start <= generated_at <= allowed_end, (
        f"Date/heure hors de la plage locale du test : "
        f"{generated_at} n'est pas entre {allowed_start} et {allowed_end}"
    )

    # 7. Vérifier la structure des colonnes de la liste équipements.
    assert csv_rows[4] == [
        "#ID",
        "Référence",
        "Nom",
        "Prix journalier",
        "Statut",
        "Catégorie",
        "Agence",
    ]
    