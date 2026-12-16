from re import compile
from django.conf import settings
from playwright.sync_api import Page, expect
import pytest


def login(page: Page, username: str) -> None:
    page.goto("/login/")
    page.get_by_label("Nom d'utilisateur").fill(username)
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/$"))
    expect(
        page.get_by_role("heading", name="Tableau de bord", exact=True)
    ).to_be_visible()


@pytest.fixture(autouse=True)
def reset_test_notification_to_unread(page: Page) -> None:
    page.goto("/admin/login/")
    page.locator('input[name="username"]').fill("ui_admin")
    page.locator('input[name="password"]').fill(settings.UI_TEST_PASSWORD)
    page.locator('input[type="submit"]').click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/admin/$"))

    page.goto("/admin/core/notification/")
    page.get_by_role(
        "link", name="Nouvelle location de test", exact=True
    ).click()
    page.locator('input[name="read_at_0"]').fill("")
    page.locator('input[name="read_at_1"]').fill("")
    page.locator('input[name="_save"]').click()
    expect(page).to_have_url(
        compile(r"^https?://[^/]+/admin/core/notification/$")
    )
    page.context.clear_cookies()


@pytest.mark.skip
def test_mark_all_notifications_as_read(page:Page)-> None:
    login(page, "ui_employee_a")
    
    # Naviguer les notifications
    notif_icon = page.get_by_role('link', name="Notifications")
    expect(notif_icon).to_be_visible()
    expect(notif_icon).to_have_attribute("href", "/notifications/")

    notif_icon.click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/notifications/$"))
    expect(page.get_by_role("heading", name="Notifications", exact=True)).to_be_visible()

    mark_as_readed_btn = page.get_by_role('button', name="Tout marquer comme lu")
    expect(mark_as_readed_btn).to_be_visible()

    unread_identifier = page.locator('span[aria-label="Non lu"]')
    expect(unread_identifier).to_be_visible()

    mark_as_readed_btn.click()
    expect(unread_identifier).not_to_be_visible()
    expect(mark_as_readed_btn).not_to_be_visible()

def test_if_notification_is_readed(
    page: Page, reset_test_notification_to_unread: None
) -> None:
    login(page, "ui_employee_a")

    # Naviguer les notifications
    notif_icon = page.get_by_role("link", name="Notifications")
    expect(notif_icon).to_be_visible()
    expect(notif_icon).to_have_attribute("href", "/notifications/")

    notif_icon.click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/notifications/$"))
    expect(page.get_by_role("heading", name="Notifications", exact=True)).to_be_visible()

    notification_card = page.get_by_role("article").filter(
        has=page.get_by_role(
            "heading", name="Nouvelle location de test", exact=True
        )
    )
    expect(notification_card).to_be_visible()
    expect(notification_card.locator('span[aria-label="Non lu"]')).to_be_visible()
    unread_count = page.locator('span[aria-label="Non lu"]').count()

    notification_card.get_by_role("button", name="Ouvrir").click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/locations/\d+/$"))
    expect(
        page.get_by_role(
            "heading", name=compile(r"Contrat de location #\d+"), exact=True
        )
    ).to_be_visible()

    page.goto("/notifications/")
    notification_card = page.get_by_role("article").filter(
        has=page.get_by_role(
            "heading", name="Nouvelle location de test", exact=True
        )
    )
    expect(notification_card).to_be_visible()
    expect(notification_card.locator('span[aria-label="Lu"]')).to_be_visible()
    expect(notification_card.locator('span[aria-label="Non lu"]')).to_have_count(0)
    expect(page.locator('span[aria-label="Non lu"]')).to_have_count(
        unread_count - 1
    )

    mark_all_as_read_button = page.get_by_role(
        "button", name="Tout marquer comme lu"
    )
    expect(mark_all_as_read_button).not_to_be_visible()