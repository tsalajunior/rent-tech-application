import csv
import json
import struct
from io import StringIO
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.template.loader import get_template
from django.test import (
    Client as DjangoTestClient,
    RequestFactory,
    SimpleTestCase,
    TestCase,
    override_settings,
)
from django.urls import resolve, reverse
from types import SimpleNamespace
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import Mock, patch

from django.contrib.auth.models import User
from django.utils import timezone
from reportlab.platypus import Paragraph as ReportLabParagraph

from .forms import LocationForm, ProlongationLocationForm
from .models import (
    Agence,
    Categorie,
    Client,
    Equipement,
    Location,
    LocationEquipement,
    Notification,
    ProlongationLocation,
    ProfilEmploye,
)
from .views import (
    _arrondir_montant,
    _financial_pdf_response,
    _prix_location,
    liste_clients,
    liste_locations,
    retourner_location,
    telecharger_location_pdf,
)


class LocationUrlTests(SimpleTestCase):
    def test_legacy_location_list_url_resolves(self):
        match = resolve("/liste_locations/")

        self.assertEqual(match.func, liste_locations)

    def test_named_location_list_url_remains_canonical(self):
        self.assertEqual(reverse("core:liste_locations"), "/locations/")

    def test_clients_list_url_resolves(self):
        self.assertEqual(resolve("/clients/").func, liste_clients)

    def test_location_pdf_url_resolves(self):
        self.assertEqual(
            resolve("/locations/12/pdf/").func, telecharger_location_pdf
        )

    def test_location_extension_url_resolves(self):
        self.assertEqual(
            resolve("/locations/12/prolonger/").url_name, "etendre_location"
        )


class Custom404Tests(TestCase):
    @override_settings(DEBUG=False)
    def test_anonymous_user_is_redirected_to_login_from_404(self):
        response = self.client.get("/lien-invalide/")

        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "Page not found (404)", status_code=404)
        self.assertContains(response, 'href="/login/"', status_code=404)
        self.assertContains(response, "Aller à la page de connexion", status_code=404)
        self.assertNotContains(response, 'href="/"', status_code=404)

    @override_settings(DEBUG=False)
    def test_authenticated_user_is_redirected_to_dashboard_from_404(self):
        user = User.objects.create_user(
            username="404-user",
            password="404-password",
        )
        self.client.force_login(user)

        response = self.client.get("/lien-invalide/")

        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "Page not found (404)", status_code=404)
        self.assertContains(
            response,
            f'href="{reverse("core:dashboard")}"',
            status_code=404,
        )
        self.assertContains(response, "Retourner au tableau de bord", status_code=404)
        self.assertNotContains(response, 'href="/login/"', status_code=404)


class PwaTests(SimpleTestCase):
    def test_manifest_declares_installable_app_and_valid_icon_sizes(self):
        manifest_path = (
            Path(__file__).resolve().parent
            / "static"
            / "core"
            / "manifest.webmanifest"
        )
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

        self.assertEqual(manifest["start_url"], "/")
        self.assertEqual(manifest["scope"], "/")
        self.assertEqual(manifest["display"], "standalone")
        self.assertEqual(
            {icon["sizes"] for icon in manifest["icons"] if icon["purpose"] == "any"},
            {"192x192", "512x512"},
        )

        for icon in manifest["icons"]:
            icon_path = manifest_path.parent / icon["src"]
            with icon_path.open("rb") as icon_file:
                header = icon_file.read(24)
            self.assertEqual(header[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(
                struct.unpack(">II", header[16:24]),
                tuple(int(dimension) for dimension in icon["sizes"].split("x")),
            )

    def test_login_page_uses_local_css_and_manifest(self):
        response = self.client.get(reverse("login"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'href="/static/core/manifest.webmanifest"')
        self.assertContains(response, 'href="/static/core/css/output.css"')
        self.assertNotContains(response, "cdn.tailwindcss.com")

    def test_service_worker_is_root_scoped_and_not_cached(self):
        response = self.client.get("/service-worker.js")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Service-Worker-Allowed"], "/")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertContains(response, 'if (request.mode === "navigate")')
        self.assertContains(response, 'url.pathname.startsWith("/static/")')


class LocationTemplateTests(SimpleTestCase):
    def test_location_templates_are_loadable(self):
        get_template("core/pages/liste_locations.html")
        get_template("core/pages/location_form.html")

    def test_location_detail_renders_pdf_button(self):
        html = get_template("core/pages/location_detail.html").render(
            {
                "location": SimpleNamespace(
                    id=12,
                    agence=SimpleNamespace(nom="Agence de test"),
                    employe=SimpleNamespace(username="employe"),
                    client=SimpleNamespace(
                        nom="Martin",
                        prenom="Alice",
                        email="alice@example.test",
                        telephone="0123456789",
                    ),
                    date_debut=date(2026, 11, 1),
                    retour_prevue=date(2026, 11, 5),
                    retour_reelle=date(2026, 11, 7),
                    statut="terminee",
                    lignes_location=SimpleNamespace(all=lambda: []),
                    montant_total=Decimal("100.00"),
                    penalite_retard=Decimal("10.00"),
                    caution=Decimal("50.00"),
                    montant_loyer_a_rembourser=Decimal("0.00"),
                    montant_caution_a_rembourser=Decimal("50.00"),
                    montant_loyer_conserve=Decimal("0.00"),
                ),
                "prolongation_form": ProlongationLocationForm(),
                "renttech_name": "RentTech",
                "renttech_description": (
                    "Système de location de matériels informatiques et électroniques."
                ),
            }
        )

        self.assertIn("RentTech_Logo.jpg", html)
        self.assertIn("RentTech", html)
        self.assertIn(
            "Système de location de matériels informatiques et électroniques.",
            html,
        )
        self.assertIn("Générer le PDF", html)
        self.assertIn(reverse("core:telecharger_location_pdf", args=[12]), html)
        self.assertIn("Retour réel :</span> 07/11/2026", html)

    def test_location_form_renders_client_agency_map_as_json(self):
        html = get_template("core/pages/location_form.html").render(
            {"client_agence_map": {1: 2}}
        )

        self.assertIn(
            '<script id="client-agence-map" type="application/json">{"1": 2}</script>',
            html,
        )
        self.assertNotIn("{% for c in clients %}", html)

    def test_dashboard_renders_included_templates(self):
        html = get_template("core/pages/dashboard.html").render(
            {
                "user": SimpleNamespace(username="test", is_superuser=False),
                "agence_libelle": "Agence de test",
                "total_clients": 1,
                "total_equipements": 2,
                "locations_en_cours": 3,
                "chiffre_affaires": Decimal("12.34"),
            }
        )

        self.assertIn("Total clients", html)
        self.assertIn("Chiffre d'affaires généré", html)
        self.assertIn("12,34 €", html)
        self.assertIn("Voir les équipements", html)
        self.assertNotIn("{% include", html)


class LocationPdfTests(SimpleTestCase):
    def creer_location_pdf(self, statut, retour_reelle):
        return SimpleNamespace(
            id=12,
            statut=statut,
            agence=SimpleNamespace(nom="Agence de test"),
            employe=SimpleNamespace(username="employe"),
            client=SimpleNamespace(
                nom="Martin",
                prenom="Alice",
                email="alice@example.test",
                telephone="0123456789",
            ),
            date_debut=date(2026, 11, 1),
            retour_prevue=date(2026, 11, 5),
            retour_reelle=retour_reelle,
            lignes_location=SimpleNamespace(
                all=lambda: [
                    SimpleNamespace(
                        equipement=SimpleNamespace(
                            nom="Perceuse", reference="REF-1"
                        ),
                        prix_journalier_applique=Decimal("25.00"),
                    )
                ]
            ),
            montant_total=Decimal("100.00"),
            penalite_retard=Decimal("10.00"),
            caution=Decimal("50.00"),
            montant_loyer_a_rembourser=(
                Decimal("90.00") if statut == "annulee" else Decimal("0.00")
            ),
            montant_loyer_conserve=(
                Decimal("10.00") if statut == "annulee" else Decimal("0.00")
            ),
            montant_caution_a_rembourser=(
                Decimal("50.00") if statut == "annulee" else Decimal("40.00")
            ),
            montant_total_a_rembourser=(
                Decimal("140.00") if statut == "annulee" else Decimal("40.00")
            ),
        )

    def test_pdf_download_returns_a_pdf_attachment(self):
        location = self.creer_location_pdf("terminee", date(2026, 11, 7))
        request = RequestFactory().get("/locations/12/pdf/")
        request.user = SimpleNamespace(is_superuser=True)

        with (
            patch("core.views.get_object_or_404", return_value=location),
            patch("core.views.Paragraph", wraps=ReportLabParagraph) as paragraph,
        ):
            response = telecharger_location_pdf.__wrapped__(request, 12)

        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertEqual(
            response["Content-Disposition"],
            'attachment; filename="location-12.pdf"',
        )
        self.assertTrue(response.content.startswith(b"%PDF-"))
        self.assertIn(b"/Subtype /Image", response.content)
        self.assertTrue(
            any(
                "Retour réel : 07/11/2026" in call.args[0]
                for call in paragraph.call_args_list
            )
        )
        self.assertTrue(
            any(
                "Clôture — remboursement à effectuer" in call.args[0]
                and "Caution restante après imputation des pénalités : 40.00 €"
                in call.args[0]
                and "Total à rembourser au client : 40.00 €" in call.args[0]
                for call in paragraph.call_args_list
            )
        )

    def test_cancelled_rental_pdf_includes_refund_breakdown(self):
        location = self.creer_location_pdf("annulee", None)
        request = RequestFactory().get("/locations/12/pdf/")
        request.user = SimpleNamespace(is_superuser=True)

        with (
            patch("core.views.get_object_or_404", return_value=location),
            patch("core.views.Paragraph", wraps=ReportLabParagraph) as paragraph,
        ):
            response = telecharger_location_pdf.__wrapped__(request, 12)

        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(
            any(
                "Annulation — remboursement à effectuer" in call.args[0]
                and "Loyer remboursé au client (90 %) : 90.00 €" in call.args[0]
                and "Loyer conservé par l'agence (10 %) : 10.00 €" in call.args[0]
                and "Caution remboursée intégralement : 50.00 €" in call.args[0]
                and "Total à rembourser au client : 140.00 €" in call.args[0]
                for call in paragraph.call_args_list
            )
        )


class LocationReturnTests(SimpleTestCase):
    def test_closing_location_uses_local_return_date(self):
        returned_on = date(2026, 11, 7)
        location = SimpleNamespace(
            id=12,
            pk=12,
            client="Client test",
            retour_reelle=None,
            statut="en_cours",
            lignes_location=SimpleNamespace(values_list=Mock(return_value=[])),
            penalite_retard=Decimal("0.00"),
            montant_caution_a_rembourser=Decimal("50.00"),
            calculer_penalite_retard=Mock(return_value=Decimal("0.00")),
            save=Mock(),
        )
        request = RequestFactory().post("/locations/12/retourner/")
        request.user = SimpleNamespace(is_superuser=True)

        with (
            patch("core.views.get_object_or_404", return_value=location),
            patch("core.views.timezone.localdate", return_value=returned_on),
            patch("core.views.messages.success"),
            patch("core.views.transaction.atomic"),
            patch("core.views.notify_location_event"),
        ):
            retourner_location.__wrapped__(request, 12)

        self.assertEqual(location.retour_reelle, returned_on)
        self.assertEqual(location.statut, "terminee")


class LocationBusinessRuleTests(SimpleTestCase):
    def test_cancellation_is_allowed_through_24_hours_and_not_after(self):
        created_at = timezone.now()
        location = Location(
            statut="en_cours",
            date_creation=created_at,
            date_debut=date(2026, 11, 1),
            retour_prevue=date(2026, 11, 5),
        )

        with patch(
            "core.models.timezone.now",
            return_value=created_at + timedelta(hours=24),
        ):
            self.assertTrue(location.est_annulable)
        with patch(
            "core.models.timezone.now",
            return_value=created_at + timedelta(hours=24, seconds=1),
        ):
            self.assertFalse(location.est_annulable)

    def test_cancellation_refund_is_90_percent_plus_full_deposit(self):
        location = Location(
            statut="annulee",
            montant_total=Decimal("30.00"),
            caution=Decimal("15.00"),
        )

        self.assertEqual(location.montant_loyer_a_rembourser, Decimal("27.00"))
        self.assertEqual(location.montant_loyer_conserve, Decimal("3.00"))
        self.assertEqual(location.montant_caution_a_rembourser, Decimal("15.00"))
        self.assertEqual(location.montant_total_a_rembourser, Decimal("42.00"))

    def test_return_refunds_only_the_deposit(self):
        location = Location(
            statut="terminee",
            retour_reelle=date(2026, 11, 4),
            montant_total=Decimal("30.00"),
            caution=Decimal("15.00"),
        )

        self.assertEqual(location.montant_loyer_a_rembourser, Decimal("0.00"))
        self.assertEqual(location.montant_caution_a_rembourser, Decimal("15.00"))
        self.assertEqual(location.montant_total_a_rembourser, Decimal("15.00"))

    def test_late_penalties_are_deducted_from_deposit_refund_without_negative_refund(self):
        location = Location(
            statut="terminee",
            retour_reelle=date(2026, 11, 8),
            montant_total=Decimal("100.00"),
            caution=Decimal("50.00"),
            penalite_retard=Decimal("20.00"),
        )
        self.assertEqual(location.montant_caution_a_rembourser, Decimal("30.00"))

        location.penalite_retard = Decimal("60.00")
        self.assertEqual(location.montant_caution_a_rembourser, Decimal("0.00"))

    def test_returned_location_is_displayed_as_completed(self):
        location = Location(
            date_debut=date(2026, 11, 1),
            retour_prevue=date(2026, 11, 5),
            retour_reelle=date(2026, 11, 6),
            statut="en_cours",
        )

        self.assertEqual(location.statut_affiche, "terminee")

    def test_unreturned_location_past_due_is_displayed_as_late(self):
        location = Location(
            date_debut=date(2026, 11, 1),
            retour_prevue=date(2026, 11, 5),
            retour_reelle=None,
            statut="etendue",
        )

        with patch("core.models.timezone.localdate", return_value=date(2026, 11, 6)):
            self.assertEqual(location.statut_affiche, "retard")

    def test_location_total_uses_decimal_arithmetic(self):
        equipment = [
            SimpleNamespace(prix_journalier=Decimal("0.10")),
            SimpleNamespace(prix_journalier=Decimal("0.20")),
        ]

        self.assertEqual(_prix_location(equipment, 3), Decimal("0.90"))

    def test_money_rounding_uses_half_up_for_currency(self):
        self.assertEqual(_arrondir_montant(Decimal("0.045")), Decimal("0.05"))

    def test_late_penalty_is_ten_percent_of_rental_total_per_day(self):
        location = Location(
            retour_prevue=date(2026, 11, 5),
            montant_total=Decimal("100.00"),
        )

        self.assertEqual(
            location.calculer_penalite_retard(date(2026, 11, 8)),
            Decimal("30.00"),
        )

    def test_on_time_return_has_no_late_penalty(self):
        location = Location(
            retour_prevue=date(2026, 11, 5),
            montant_total=Decimal("100.00"),
        )

        self.assertEqual(
            location.calculer_penalite_retard(date(2026, 11, 5)),
            Decimal("0.00"),
        )

    def test_extension_form_rejects_invalid_date(self):
        form = ProlongationLocationForm({"nouvelle_date": "not-a-date"})

        self.assertFalse(form.is_valid())


class LocationLifecycleIntegrationTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="admin", email="admin@example.test", password="test-password"
        )
        self.agence = Agence.objects.create(
            nom="Agence test", ville="Paris", adresse="1 rue test"
        )
        self.categorie = Categorie.objects.create(nom="Informatique")
        self.client_record = Client.objects.create(
            nom="Martin",
            prenom="Alice",
            email="alice@example.test",
            telephone="0102030405",
            agence=self.agence,
        )
        self.equipement = Equipement.objects.create(
            reference="REF-1",
            nom="Ordinateur",
            prix_journalier=Decimal("10.00"),
            categorie=self.categorie,
            agence=self.agence,
        )
        self.client.force_login(self.admin)
        self.today = date.today()

    def creer_location(self, equipement=None, statut="en_cours", retour_reelle=None):
        location = Location.objects.create(
            client=self.client_record,
            agence=self.agence,
            employe=self.admin,
            statut=statut,
            date_debut=self.today,
            retour_prevue=self.today + timedelta(days=3),
            retour_reelle=retour_reelle,
            caution=Decimal("15.00"),
            montant_total=Decimal("30.00"),
            penalite_retard=Decimal("0.00"),
        )
        if equipement:
            LocationEquipement.objects.create(
                location=location,
                equipement=equipement,
                prix_journalier_applique=Decimal("10.00"),
            )
        return location

    def test_location_list_paginates_ten_and_shows_navigation(self):
        created_locations = [
            self.creer_location() for _ in range(21)
        ]

        first_page = self.client.get(reverse("core:liste_locations"))
        second_page = self.client.get(
            reverse("core:liste_locations"), {"page": 2}
        )
        last_page = self.client.get(
            reverse("core:liste_locations"), {"page": 3}
        )

        self.assertEqual(first_page.status_code, 200)
        self.assertEqual(first_page.context["page_obj"].paginator.per_page, 10)
        self.assertEqual(len(first_page.context["locations"]), 10)
        self.assertEqual(len(second_page.context["locations"]), 10)
        self.assertEqual(len(last_page.context["locations"]), 1)
        self.assertEqual(
            first_page.context["page_obj"].paginator.count, 21
        )
        self.assertContains(first_page, "Affichage de")
        self.assertContains(first_page, "Page 1 / 3")
        self.assertContains(first_page, "?page=2")
        self.assertContains(second_page, "?page=1")
        self.assertContains(second_page, "?page=3")
        self.assertEqual(
            first_page.context["locations"][0].pk,
            created_locations[-1].pk,
        )

    def test_location_list_filters_start_date_by_preset_and_custom_range(self):
        locations_in_recent_period = []
        for days_ago in range(12):
            location = self.creer_location()
            location.date_debut = self.today - timedelta(days=days_ago * 5)
            location.save(update_fields=["date_debut"])
            locations_in_recent_period.append(location)

        older_location = self.creer_location()
        older_location.date_debut = self.today - timedelta(days=120)
        older_location.save(update_fields=["date_debut"])

        preset_response = self.client.get(
            reverse("core:liste_locations"), {"periode": "3m"}
        )
        self.assertEqual(preset_response.status_code, 200)
        self.assertEqual(preset_response.context["page_obj"].paginator.count, 12)
        self.assertEqual(len(preset_response.context["locations"]), 10)
        self.assertContains(preset_response, "Page 1 / 2")
        self.assertContains(preset_response, "periode=3m")

        filtered_page = self.client.get(
            reverse("core:liste_locations"),
            {"periode": "3m", "page": 2},
        )
        self.assertEqual(len(filtered_page.context["locations"]), 2)
        self.assertContains(filtered_page, "periode=3m")
        self.assertRegex(
            filtered_page.content.decode(),
            r'href="\?page=1(?:&amp;|&)periode=3m"',
        )

        custom_response = self.client.get(
            reverse("core:liste_locations"),
            {
                "date_debut": (self.today - timedelta(days=10)).isoformat(),
                "date_fin": (self.today - timedelta(days=5)).isoformat(),
            },
        )
        custom_ids = {
            location.pk for location in custom_response.context["locations"]
        }
        expected_ids = {
            location.pk
            for location in locations_in_recent_period
            if self.today - timedelta(days=10)
            <= location.date_debut
            <= self.today - timedelta(days=5)
        }
        self.assertEqual(custom_response.context["page_obj"].paginator.count, 2)
        self.assertSetEqual(custom_ids, expected_ids)
        self.assertNotIn(older_location.pk, custom_ids)
        self.assertContains(custom_response, 'value="personnalisee" selected')

    def test_return_closes_location_and_releases_equipment_once(self):
        location = self.creer_location(equipement=self.equipement)
        self.equipement.statut = "loue"
        self.equipement.save(update_fields=["statut"])

        response = self.client.post(
            reverse("core:retourner_location", args=[location.pk])
        )
        location.refresh_from_db()
        self.equipement.refresh_from_db()
        return_date = location.retour_reelle

        self.assertEqual(response.status_code, 302)
        self.assertEqual(location.statut, "terminee")
        self.assertEqual(return_date, self.today)
        self.assertEqual(self.equipement.statut, "disponible")

        self.client.post(reverse("core:retourner_location", args=[location.pk]))
        location.refresh_from_db()
        self.assertEqual(location.retour_reelle, return_date)

    def test_location_can_be_cancelled_within_24_hours_and_refund_is_calculated(self):
        location = self.creer_location(equipement=self.equipement)
        self.equipement.statut = "loue"
        self.equipement.save(update_fields=["statut"])
        list_response = self.client.get(reverse("core:liste_locations"))

        self.assertContains(list_response, "Annuler la location")
        self.assertContains(
            list_response, reverse("core:annuler_location", args=[location.pk])
        )

        response = self.client.post(
            reverse("core:annuler_location", args=[location.pk]), follow=True
        )

        location.refresh_from_db()
        self.equipement.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(location.statut, "annulee")
        self.assertEqual(location.montant_total_a_rembourser, Decimal("42.00"))
        self.assertEqual(self.equipement.statut, "disponible")
        self.assertContains(response, "27.00 € sur le loyer")
        self.assertContains(response, "3.00 €")

    def test_cancellation_after_24_hours_is_rejected_and_shown_as_unavailable(self):
        location = self.creer_location(equipement=self.equipement)
        location.date_creation = timezone.now() - timedelta(hours=25)
        location.save(update_fields=["date_creation"])
        self.equipement.statut = "loue"
        self.equipement.save(update_fields=["statut"])

        response = self.client.post(
            reverse("core:annuler_location", args=[location.pk]), follow=True
        )

        location.refresh_from_db()
        self.equipement.refresh_from_db()
        self.assertEqual(location.statut, "en_cours")
        self.assertEqual(self.equipement.statut, "loue")
        self.assertContains(response, "délai de 24 heures est dépassé")
        self.assertContains(response, "Annulation impossible : délai de 24 h dépassé")

    def test_return_message_says_only_the_deposit_is_refunded(self):
        location = self.creer_location(equipement=self.equipement)
        self.equipement.statut = "loue"
        self.equipement.save(update_fields=["statut"])

        response = self.client.post(
            reverse("core:retourner_location", args=[location.pk]), follow=True
        )

        self.assertContains(response, "Caution restante à rembourser : 15.00 €")
        self.assertContains(response, "Aucun remboursement du loyer.")

    def test_creation_rejects_equipment_in_maintenance(self):
        self.equipement.statut = "maintenance"
        self.equipement.save(update_fields=["statut"])

        response = self.client.post(
            reverse("core:creer_location"),
            {
                "client": self.client_record.pk,
                "agence": self.agence.pk,
                "date_debut": self.today.isoformat(),
                "retour_prevue": (self.today + timedelta(days=2)).isoformat(),
                "caution": "10.00",
                "equipements": [self.equipement.pk],
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Location.objects.count(), 0)
        self.equipement.refresh_from_db()
        self.assertEqual(self.equipement.statut, "maintenance")

    def test_creation_rejects_equipment_already_linked_to_active_rental(self):
        self.creer_location(equipement=self.equipement)

        response = self.client.post(
            reverse("core:creer_location"),
            {
                "client": self.client_record.pk,
                "agence": self.agence.pk,
                "date_debut": self.today.isoformat(),
                "retour_prevue": (self.today + timedelta(days=2)).isoformat(),
                "caution": "10.00",
                "equipements": [self.equipement.pk],
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Location.objects.count(), 1)

    def test_creation_reserves_equipment_and_calculates_amounts(self):
        response = self.client.post(
            reverse("core:creer_location"),
            {
                "client": self.client_record.pk,
                "agence": self.agence.pk,
                "date_debut": self.today.isoformat(),
                "retour_prevue": (self.today + timedelta(days=2)).isoformat(),
                "caution": "10.00",
                "equipements": [self.equipement.pk],
            },
        )

        location = Location.objects.get()
        self.equipement.refresh_from_db()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(location.montant_total, Decimal("20.00"))
        self.assertEqual(location.caution, Decimal("10.00"))
        self.assertEqual(self.equipement.statut, "loue")

    def test_equipment_in_active_rental_cannot_be_modified_or_deleted(self):
        location = self.creer_location(equipement=self.equipement)
        self.equipement.statut = "loue"
        self.equipement.save(update_fields=["statut"])

        response = self.client.post(
            reverse("core:equipement_modifier", args=[self.equipement.pk]),
            {
                "reference": self.equipement.reference,
                "nom": self.equipement.nom,
                "categorie": self.categorie.pk,
                "agence": self.agence.pk,
                "prix_journalier": "10.00",
                "statut": "disponible",
            },
            follow=True,
        )
        self.equipement.refresh_from_db()

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ne peut pas être modifié")
        self.assertEqual(self.equipement.statut, "loue")
        self.client.post(
            reverse("core:equipement_modifier", args=[self.equipement.pk]),
            {
                "reference": self.equipement.reference,
                "nom": "Nom modifié",
                "categorie": self.categorie.pk,
                "agence": self.agence.pk,
                "prix_journalier": "10.00",
                "statut": "loue",
            },
        )
        self.equipement.refresh_from_db()
        self.assertEqual(self.equipement.nom, "Ordinateur")

        self.client.post(
            reverse("core:equipement_supprimer", args=[self.equipement.pk])
        )
        self.assertTrue(Equipement.objects.filter(pk=self.equipement.pk).exists())
        self.assertTrue(
            LocationEquipement.objects.filter(
                location=location, equipement=self.equipement
            ).exists()
        )

    def test_category_with_equipment_cannot_be_deleted_and_user_is_notified(self):
        response = self.client.post(
            reverse("core:categorie_supprimer", args=[self.categorie.pk]),
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(Categorie.objects.filter(pk=self.categorie.pk).exists())
        self.assertContains(response, "contient encore des équipements")

    def test_empty_category_deletion_requires_post(self):
        empty_category = Categorie.objects.create(nom="Sans équipement")

        get_response = self.client.get(
            reverse("core:categorie_supprimer", args=[empty_category.pk])
        )
        self.assertEqual(get_response.status_code, 302)
        self.assertTrue(Categorie.objects.filter(pk=empty_category.pk).exists())

        post_response = self.client.post(
            reverse("core:categorie_supprimer", args=[empty_category.pk])
        )
        self.assertEqual(post_response.status_code, 302)
        self.assertFalse(Categorie.objects.filter(pk=empty_category.pk).exists())

    def test_client_list_paginates_ten_and_preserves_filters(self):
        Client.objects.bulk_create(
            [
                Client(
                    nom=f"Client {index}",
                    email=f"client{index}@example.test",
                    telephone="0102030405",
                    agence=self.agence,
                )
                for index in range(11)
            ]
        )

        response = self.client.get(
            reverse("core:liste_clients"),
            {"page": 2, "q": "Client", "sort": "nom"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["clients"]), 1)
        self.assertEqual(response.context["clients"].paginator.per_page, 10)
        self.assertRegex(
            response.content.decode(),
            r'href="\?page=1(?:&amp;|&)q=Client(?:&amp;|&)sort=nom"',
        )

    def test_extension_adds_saved_daily_rate_and_audit_record(self):
        location = self.creer_location(equipement=self.equipement)
        response = self.client.post(
            reverse("core:etendre_location", args=[location.pk]),
            {
                "nouvelle_date": (
                    location.retour_prevue + timedelta(days=2)
                ).isoformat()
            },
        )

        location.refresh_from_db()
        extension = ProlongationLocation.objects.get(location=location)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(location.statut, "etendue")
        self.assertEqual(location.montant_total, Decimal("50.00"))
        self.assertEqual(location.caution, Decimal("25.00"))
        self.assertEqual(extension.montant_supplementaire, Decimal("20.00"))
        self.assertEqual(extension.employe, self.admin)

    def test_extension_after_deadline_adds_ten_percent_penalty_per_late_day(self):
        location = self.creer_location(equipement=self.equipement)
        location.retour_prevue = self.today - timedelta(days=2)
        location.save(update_fields=["retour_prevue"])

        response = self.client.post(
            reverse("core:etendre_location", args=[location.pk]),
            {
                "nouvelle_date": (
                    self.today + timedelta(days=2)
                ).isoformat()
            },
        )

        location.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(location.penalite_retard, Decimal("6.00"))
        self.assertEqual(location.montant_total, Decimal("70.00"))

    def test_late_return_records_ten_percent_penalty_for_each_day(self):
        location = self.creer_location(equipement=self.equipement)
        location.retour_prevue = self.today - timedelta(days=3)
        location.save(update_fields=["retour_prevue"])
        self.equipement.statut = "loue"
        self.equipement.save(update_fields=["statut"])

        self.client.post(reverse("core:retourner_location", args=[location.pk]))

        location.refresh_from_db()
        self.assertEqual(location.penalite_retard, Decimal("9.00"))

    def test_active_location_detail_exposes_extension_form(self):
        location = self.creer_location(equipement=self.equipement)

        response = self.client.get(
            reverse("core:detail_location", args=[location.pk])
        )

        self.assertContains(response, "Prolonger la location")
        self.assertContains(
            response, reverse("core:etendre_location", args=[location.pk])
        )

    def test_employee_from_another_agency_cannot_extend_location(self):
        location = self.creer_location(equipement=self.equipement)
        other_agency = Agence.objects.create(
            nom="Autre agence", ville="Lyon", adresse="2 rue test"
        )
        employee = User.objects.create_user(
            username="employee", password="test-password"
        )
        ProfilEmploye.objects.create(user=employee, agence=other_agency)
        self.client.force_login(employee)

        response = self.client.post(
            reverse("core:etendre_location", args=[location.pk]),
            {
                "nouvelle_date": (
                    location.retour_prevue + timedelta(days=2)
                ).isoformat()
            },
        )

        location.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(location.statut, "en_cours")
        self.assertFalse(ProlongationLocation.objects.filter(location=location).exists())

    def test_existing_rental_can_be_modified_without_changing_its_past_start_date(self):
        location = self.creer_location()
        location.date_debut = self.today - timedelta(days=2)
        location.save(update_fields=["date_debut"])
        form = LocationForm(
            {
                "client": self.client_record.pk,
                "agence": self.agence.pk,
                "date_debut": location.date_debut.isoformat(),
                "retour_prevue": location.retour_prevue.isoformat(),
                "caution": "15.00",
            },
            instance=location,
            user=self.admin,
        )

        self.assertTrue(form.is_valid(), form.errors)

    def test_invalid_equipment_during_modification_does_not_release_old_equipment(self):
        location = self.creer_location(equipement=self.equipement)
        self.equipement.statut = "loue"
        self.equipement.save(update_fields=["statut"])
        equipment_in_maintenance = Equipement.objects.create(
            reference="REF-2",
            nom="Équipement en maintenance",
            prix_journalier=Decimal("15.00"),
            statut="maintenance",
            categorie=self.categorie,
            agence=self.agence,
        )

        response = self.client.post(
            reverse("core:modifier_location", args=[location.pk]),
            {
                "client": self.client_record.pk,
                "agence": self.agence.pk,
                "date_debut": location.date_debut.isoformat(),
                "retour_prevue": location.retour_prevue.isoformat(),
                "caution": "15.00",
                "equipements": [equipment_in_maintenance.pk],
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            LocationEquipement.objects.filter(
                location=location, equipement=self.equipement
            ).exists()
        )
        self.equipement.refresh_from_db()
        self.assertEqual(self.equipement.statut, "loue")

    def test_completed_location_cannot_be_modified_or_deleted(self):
        location = self.creer_location(
            statut="terminee",
            retour_reelle=self.today,
        )

        self.client.post(
            reverse("core:modifier_location", args=[location.pk]),
            {"montant_total": "999.00"},
        )
        self.client.post(reverse("core:supprimer_location", args=[location.pk]))

        self.assertTrue(Location.objects.filter(pk=location.pk).exists())
        location.refresh_from_db()
        self.assertEqual(location.montant_total, Decimal("30.00"))


class AuthorizationRegressionTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="central-admin",
            email="central-admin@example.test",
            password="test-password",
        )
        self.agence = Agence.objects.create(
            nom="Agence test", ville="Paris", adresse="1 rue test"
        )
        self.autre_agence = Agence.objects.create(
            nom="Autre agence", ville="Lyon", adresse="2 rue test"
        )
        self.employee = User.objects.create_user(
            username="employee", password="test-password"
        )
        ProfilEmploye.objects.create(user=self.employee, agence=self.agence)
        self.client_record = Client.objects.create(
            nom="Martin",
            prenom="Alice",
            email="alice@example.test",
            telephone="0102030405",
            agence=self.agence,
        )
        self.other_client = Client.objects.create(
            nom="Durand",
            prenom="Bob",
            email="bob@example.test",
            telephone="0102030406",
            agence=self.autre_agence,
        )

    def test_agency_views_are_restricted_to_superusers(self):
        self.client.force_login(self.employee)
        requests = (
            ("get", "core:liste_agences", ()),
            ("get", "core:exporter_agences_csv", ()),
            ("get", "core:agence_ajouter", ()),
            ("get", "core:agence_modifier", (self.agence.pk,)),
            ("post", "core:agence_supprimer", (self.autre_agence.pk,)),
        )

        for method, route_name, args in requests:
            with self.subTest(route=route_name, method=method):
                response = getattr(self.client, method)(
                    reverse(route_name, args=args)
                )
                self.assertRedirects(response, reverse("core:dashboard"))

        self.assertTrue(Agence.objects.filter(pk=self.autre_agence.pk).exists())

    def test_agency_deletion_requires_post(self):
        self.client.force_login(self.admin)
        agence_vide = Agence.objects.create(
            nom="Agence vide", ville="Nantes", adresse="3 rue test"
        )
        delete_url = reverse("core:agence_supprimer", args=[agence_vide.pk])

        response = self.client.get(delete_url)
        self.assertRedirects(response, reverse("core:liste_agences"))
        self.assertTrue(Agence.objects.filter(pk=agence_vide.pk).exists())

        response = self.client.post(delete_url)
        self.assertRedirects(response, reverse("core:liste_agences"))
        self.assertFalse(Agence.objects.filter(pk=agence_vide.pk).exists())

    def test_employee_cannot_move_client_to_another_agency(self):
        self.client.force_login(self.employee)
        response = self.client.post(
            reverse("core:client_modifier", args=[self.client_record.pk]),
            {
                "nom": "Martin modifié",
                "prenom": "Alice",
                "email": "alice.updated@example.test",
                "telephone": "0102030405",
                "agence": self.autre_agence.pk,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("agence", response.context["form"].errors)
        self.client_record.refresh_from_db()
        self.assertEqual(self.client_record.agence_id, self.agence.pk)
        self.assertEqual(self.client_record.nom, "Martin")

    def test_employee_cannot_delete_clients(self):
        self.client.force_login(self.employee)

        for client_record in (self.client_record, self.other_client):
            with self.subTest(client=client_record.pk):
                response = self.client.post(
                    reverse("core:client_supprimer", args=[client_record.pk])
                )
                self.assertRedirects(response, reverse("core:dashboard"))
                self.assertTrue(
                    Client.objects.filter(pk=client_record.pk).exists()
                )

    def test_superuser_can_delete_client_without_rentals(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("core:client_supprimer", args=[self.client_record.pk])
        )

        self.assertRedirects(response, reverse("core:liste_clients"))
        self.assertTrue(Client.objects.filter(pk=self.other_client.pk).exists())
        self.assertFalse(Client.objects.filter(pk=self.client_record.pk).exists())

    def test_user_status_change_requires_post_and_superuser(self):
        toggle_url = reverse(
            "core:utilisateur_toggle_status", args=[self.employee.pk]
        )

        self.client.force_login(self.employee)
        response = self.client.post(toggle_url)
        self.assertRedirects(response, reverse("core:dashboard"))
        self.employee.refresh_from_db()
        self.assertTrue(self.employee.is_active)

        self.client.force_login(self.admin)
        response = self.client.get(toggle_url)
        self.assertRedirects(response, reverse("core:liste_utilisateurs"))
        self.employee.refresh_from_db()
        self.assertTrue(self.employee.is_active)

        response = self.client.post(toggle_url)
        self.assertRedirects(response, reverse("core:liste_utilisateurs"))
        self.employee.refresh_from_db()
        self.assertFalse(self.employee.is_active)

    def test_user_list_offers_creation_and_export_actions(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("core:liste_utilisateurs"))

        self.assertContains(response, reverse("core:utilisateur_ajouter"))
        self.assertContains(response, reverse("core:exporter_utilisateurs_csv"))

    def test_only_superusers_can_open_user_creation(self):
        self.client.force_login(self.employee)

        response = self.client.get(reverse("core:utilisateur_ajouter"))

        self.assertRedirects(response, reverse("core:dashboard"))
        response = self.client.post(
            reverse("core:utilisateur_ajouter"),
            {"username": "unauthorized-user"},
        )
        self.assertRedirects(response, reverse("core:dashboard"))
        self.assertFalse(User.objects.filter(username="unauthorized-user").exists())

    def test_user_creation_assigns_agency_and_sets_password(self):
        self.client.force_login(self.admin)
        form_response = self.client.get(reverse("core:utilisateur_ajouter"))
        self.assertContains(form_response, "Créer un utilisateur")
        self.assertContains(form_response, "Mot de passe initial")

        response = self.client.post(
            reverse("core:utilisateur_ajouter"),
            {
                "username": "new-employee",
                "first_name": "Nouvel",
                "last_name": "Employe",
                "email": "new-employee@example.test",
                "agence": self.agence.pk,
                "is_active": "on",
                "password1": "Initial-Strong-Password-908!",
                "password2": "Initial-Strong-Password-908!",
            },
        )

        self.assertRedirects(response, reverse("core:liste_utilisateurs"))
        created_user = User.objects.get(username="new-employee")
        self.assertTrue(created_user.is_active)
        self.assertFalse(created_user.is_staff)
        self.assertFalse(created_user.is_superuser)
        self.assertTrue(
            created_user.check_password("Initial-Strong-Password-908!")
        )
        self.assertEqual(created_user.profil.agence_id, self.agence.pk)

    def test_user_creation_rejects_mismatched_passwords(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("core:utilisateur_ajouter"),
            {
                "username": "invalid-new-employee",
                "first_name": "Nouvel",
                "last_name": "Employe",
                "email": "invalid-new-employee@example.test",
                "agence": self.agence.pk,
                "password1": "Initial-Strong-Password-908!",
                "password2": "Different-Strong-Password-908!",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("password2", response.context["form"].errors)
        self.assertFalse(
            User.objects.filter(username="invalid-new-employee").exists()
        )


class BrowserSessionSecurityTests(TestCase):
    def test_previous_persistent_session_cookie_is_not_reused(self):
        user = User.objects.create_user(
            username="legacy-session-user",
            password="test-password",
        )
        with override_settings(SESSION_COOKIE_NAME="sessionid"):
            previous_browser = DjangoTestClient()
            previous_browser.force_login(user)
            legacy_cookie = previous_browser.cookies["sessionid"].value

        reopened_browser = DjangoTestClient()
        reopened_browser.cookies["sessionid"] = legacy_cookie
        response = reopened_browser.get(reverse("core:dashboard"))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_login_cookie_expires_when_browser_session_ends(self):
        User.objects.create_user(
            username="session-user",
            password="test-password",
        )

        response = self.client.post(
            reverse("login"),
            {"username": "session-user", "password": "test-password"},
        )

        self.assertRedirects(response, reverse("core:dashboard"))
        session_cookie = response.cookies[settings.SESSION_COOKIE_NAME]
        self.assertEqual(session_cookie["max-age"], "")
        self.assertEqual(session_cookie["expires"], "")


class CsvExportTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="admin", email="admin@example.test", password="test-password"
        )
        self.agence = Agence.objects.create(
            nom="Agence test", ville="Paris", adresse="1 rue test"
        )
        self.autre_agence = Agence.objects.create(
            nom="Agence Lyon", ville="Lyon", adresse="2 rue test"
        )
        self.categorie = Categorie.objects.create(nom="Informatique")
        self.client_record = Client.objects.create(
            nom="Martin",
            prenom="Alice",
            email="alice@example.test",
            telephone="0102030405",
            agence=self.agence,
        )
        self.equipement = Equipement.objects.create(
            reference="REF-1",
            nom="Ordinateur",
            prix_journalier=Decimal("10.00"),
            categorie=self.categorie,
            agence=self.agence,
        )
        self.client.force_login(self.admin)
        self.today = timezone.localdate()

    def creer_location(
        self,
        *,
        statut,
        montant_total,
        caution,
        penalite=Decimal("0.00"),
        retour_prevue=None,
        retour_reelle=None,
    ):
        return Location.objects.create(
            client=self.client_record,
            agence=self.agence,
            employe=self.admin,
            statut=statut,
            date_debut=self.today - timedelta(days=3),
            retour_prevue=retour_prevue or self.today + timedelta(days=2),
            retour_reelle=retour_reelle,
            caution=Decimal(caution),
            montant_total=Decimal(montant_total),
            penalite_retard=Decimal(penalite),
        )

    def lire_csv(self, response):
        return list(csv.reader(StringIO(response.content.decode("utf-8-sig"))))

    def test_each_data_list_has_an_export_button(self):
        pages = (
            ("core:liste_equipements", "exporter_equipements_csv"),
            ("core:liste_clients", "exporter_clients_csv"),
            ("core:liste_locations", "exporter_locations_csv"),
            ("core:liste_utilisateurs", "exporter_utilisateurs_csv"),
            ("core:liste_agences", "exporter_agences_csv"),
        )
        for list_name, export_name in pages:
            with self.subTest(page=list_name):
                response = self.client.get(reverse(list_name))
                self.assertContains(response, reverse(f"core:{export_name}"))

    def test_equipment_client_user_and_agency_exports_have_expected_columns(self):
        exports = (
            (
                "core:exporter_equipements_csv",
                [
                    "#ID", "Référence", "Nom", "Prix journalier", "Statut",
                    "Catégorie", "Agence",
                ],
            ),
            (
                "core:exporter_clients_csv",
                ["#ID", "Nom", "Prénom", "Email", "Téléphone", "Agence"],
            ),
            (
                "core:exporter_utilisateurs_csv",
                [
                    "#ID", "Prénom", "Nom", "Identifiant", "Email", "Agence",
                    "Actif", "Date de création",
                ],
            ),
            (
                "core:exporter_agences_csv",
                ["#ID", "Nom", "Ville", "Adresse"],
            ),
        )
        for route_name, expected_headers in exports:
            with self.subTest(route=route_name):
                response = self.client.get(reverse(route_name))
                rows = self.lire_csv(response)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
                self.assertTrue(
                    response["Content-Disposition"].endswith(".csv\"")
                )
                header_index = 0
                if route_name == "core:exporter_equipements_csv":
                    header_index = 4
                self.assertEqual(rows[header_index], expected_headers)
                self.assertGreaterEqual(len(rows), 2)

        user_csv = self.client.get(reverse("core:exporter_utilisateurs_csv"))
        self.assertNotIn("test-password", user_csv.content.decode("utf-8-sig"))

    def test_location_csv_contains_requested_columns_and_settlement_amounts(self):
        cancelled = self.creer_location(
            statut="annulee", montant_total="100.00", caution="50.00"
        )
        normal = self.creer_location(
            statut="terminee",
            montant_total="80.00",
            caution="40.00",
            retour_reelle=self.today,
        )
        late = self.creer_location(
            statut="terminee",
            montant_total="100.00",
            caution="50.00",
            penalite="60.00",
            retour_reelle=self.today,
        )
        active_late = self.creer_location(
            statut="en_cours",
            montant_total="100.00",
            caution="50.00",
            retour_prevue=self.today - timedelta(days=2),
        )

        response = self.client.get(reverse("core:exporter_locations_csv"))
        rows = self.lire_csv(response)
        self.assertEqual(
            rows[0],
            [
                "#ID", "Client", "Agence", "Période", "Montant Total",
                "Remboursement", "Caution déposée", "Montant Final",
            ],
        )
        by_id = {int(row[0]): row for row in rows[1:]}
        self.assertEqual(by_id[cancelled.pk][5:], ["140.00", "50.00", "10.00"])
        self.assertEqual(by_id[normal.pk][5:], ["40.00", "40.00", "80.00"])
        self.assertEqual(by_id[late.pk][5:], ["0.00", "50.00", "160.00"])
        self.assertEqual(by_id[active_late.pk][5:], ["30.00", "50.00", "120.00"])

    def test_employee_exports_only_data_from_their_agency(self):
        Client.objects.create(
            nom="Durand",
            prenom="Bob",
            email="bob@example.test",
            telephone="0102030406",
            agence=self.autre_agence,
        )
        Equipement.objects.create(
            reference="REF-2",
            nom="Tablette",
            prix_journalier=Decimal("15.00"),
            categorie=self.categorie,
            agence=self.autre_agence,
        )
        employee = User.objects.create_user(
            username="employee", password="test-password"
        )
        ProfilEmploye.objects.create(user=employee, agence=self.agence)
        self.client.force_login(employee)

        for route_name in (
            "core:exporter_clients_csv",
            "core:exporter_equipements_csv",
            "core:exporter_locations_csv",
        ):
            with self.subTest(route=route_name):
                response = self.client.get(reverse(route_name))
                exported = response.content.decode("utf-8-sig")
                self.assertEqual(response.status_code, 200)
                self.assertNotIn("Agence Lyon", exported)
                self.assertNotIn("Durand", exported)
                self.assertNotIn("REF-2", exported)

        denied_users_export = self.client.get(
            reverse("core:exporter_utilisateurs_csv")
        )
        self.assertEqual(denied_users_export.status_code, 302)


class NotificationTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="admin", email="admin@example.test", password="test-password"
        )
        self.agence = Agence.objects.create(
            nom="Agence test", ville="Paris", adresse="1 rue test"
        )
        self.autre_agence = Agence.objects.create(
            nom="Agence Lyon", ville="Lyon", adresse="2 rue test"
        )
        self.employee = User.objects.create_user(
            username="employee", password="test-password"
        )
        ProfilEmploye.objects.create(user=self.employee, agence=self.agence)
        self.other_employee = User.objects.create_user(
            username="other_employee", password="test-password"
        )
        ProfilEmploye.objects.create(
            user=self.other_employee, agence=self.autre_agence
        )
        self.categorie = Categorie.objects.create(nom="Informatique")
        self.client_record = Client.objects.create(
            nom="Martin",
            prenom="Alice",
            email="alice@example.test",
            telephone="0102030405",
            agence=self.agence,
        )
        self.equipement = Equipement.objects.create(
            reference="REF-1",
            nom="Ordinateur",
            prix_journalier=Decimal("10.00"),
            categorie=self.categorie,
            agence=self.agence,
        )
        self.today = timezone.localdate()

    def creer_location(self, retour_prevue, statut="en_cours"):
        return Location.objects.create(
            client=self.client_record,
            agence=self.agence,
            employe=self.employee,
            statut=statut,
            date_debut=self.today,
            retour_prevue=retour_prevue,
            caution=Decimal("15.00"),
            montant_total=Decimal("30.00"),
        )

    def test_employee_location_event_notifies_admins_but_not_agency_users(self):
        from .notifications import notify_location_event

        location = self.creer_location(self.today + timedelta(days=2))
        notify_location_event(
            location,
            self.employee,
            "location_created",
            "Nouvelle location",
            "Une location a été créée.",
        )

        notifications = Notification.objects.all()
        self.assertEqual(notifications.count(), 1)
        self.assertSetEqual(
            set(notifications.values_list("recipient_id", flat=True)),
            {self.admin.pk},
        )
        admin_notification = notifications.get(recipient=self.admin)
        self.assertEqual(admin_notification.actor, self.employee)
        self.assertEqual(admin_notification.agence, self.agence)
        self.assertIn("employee", admin_notification.message)
        self.assertEqual(
            admin_notification.target_url,
            reverse("core:detail_location", args=[location.pk]),
        )

    def test_notification_icon_page_read_action_and_recipient_isolation(self):
        notification = Notification.objects.create(
            recipient=self.employee,
            actor=self.admin,
            agence=self.agence,
            event_type="equipment_created",
            title="Nouvel équipement",
            message="Équipement ajouté au stock.",
            target_url=reverse("core:liste_equipements"),
            event_key="equipment:1",
        )
        self.client.force_login(self.employee)

        page = self.client.get(reverse("core:liste_notifications"))
        self.assertContains(page, "Nouvel équipement")
        self.assertContains(page, "admin")
        self.assertContains(page, "Agence test")
        self.assertContains(
            page,
            reverse("core:ouvrir_notification", args=[notification.pk]),
        )
        self.assertContains(page, 'aria-label="Notifications"')
        self.assertEqual(page.context["unread_notifications_count"], 1)

        response = self.client.post(
            reverse("core:ouvrir_notification", args=[notification.pk])
        )
        notification.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], reverse("core:liste_equipements"))
        self.assertIsNotNone(notification.read_at)

        self.client.force_login(self.other_employee)
        forbidden = self.client.post(
            reverse("core:ouvrir_notification", args=[notification.pk])
        )
        self.assertEqual(forbidden.status_code, 404)

    def test_daily_reminders_are_scoped_and_idempotent(self):
        tomorrow = self.creer_location(self.today + timedelta(days=1))
        due_today = self.creer_location(self.today)
        overdue = self.creer_location(self.today - timedelta(days=1))
        self.creer_location(self.today + timedelta(days=5))
        self.creer_location(
            self.today - timedelta(days=1),
            statut="terminee",
        )
        with patch(
            "core.management.commands.envoyer_rappels_echeance.timezone.localdate",
            return_value=self.today,
        ):
            call_command("envoyer_rappels_echeance", stdout=StringIO())
            call_command("envoyer_rappels_echeance", stdout=StringIO())

        notifications = Notification.objects.order_by("event_type", "recipient_id")
        self.assertEqual(notifications.count(), 6)
        self.assertEqual(
            set(notifications.values_list("recipient_id", flat=True)),
            {self.admin.pk, self.employee.pk},
        )
        self.assertEqual(
            set(notifications.values_list("event_type", flat=True)),
            {"rental_due_tomorrow", "rental_due_today", "rental_overdue"},
        )
        self.assertTrue(
            notifications.filter(
                title="Location en retard",
                message__contains=f"#{overdue.pk}",
            ).exists()
        )
        self.assertTrue(
            notifications.filter(message__contains=f"#{tomorrow.pk}").exists()
        )
        self.assertTrue(
            notifications.filter(message__contains=f"#{due_today.pk}").exists()
        )

    def test_new_equipment_assignment_notifies_the_agency(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("core:equipement_ajouter"),
            {
                "reference": "REF-NEW",
                "nom": "Nouveau matériel",
                "prix_journalier": "20.00",
                "statut": "disponible",
                "categorie": self.categorie.pk,
                "agence": self.agence.pk,
            },
        )

        self.assertEqual(response.status_code, 302)
        notification = Notification.objects.get(recipient=self.employee)
        self.assertEqual(notification.event_type, "equipment_created")
        self.assertEqual(notification.agence, self.agence)
        self.assertIn("REF-NEW", notification.message)
        self.assertFalse(
            Notification.objects.filter(recipient=self.other_employee).exists()
        )

    def test_equipment_maintenance_change_notifies_its_agency(self):
        from .notifications import notify_equipment_event

        self.client.force_login(self.admin)
        with patch(
            "core.views.notify_equipment_event",
            wraps=notify_equipment_event,
        ) as notify:
            response = self.client.post(
                reverse("core:equipement_modifier", args=[self.equipement.pk]),
                {
                    "reference": self.equipement.reference,
                    "nom": self.equipement.nom,
                    "prix_journalier": "10.00",
                    "statut": "maintenance",
                    "categorie": self.categorie.pk,
                    "agence": self.agence.pk,
                },
            )

        self.assertEqual(response.status_code, 302)
        self.equipement.refresh_from_db()
        self.assertEqual(self.equipement.statut, "maintenance")
        self.assertTrue(notify.called)
        notification = Notification.objects.get(recipient=self.employee)
        self.assertEqual(notification.event_type, "equipment_updated")
        self.assertIn("maintenance", notification.message)
        self.assertFalse(
            Notification.objects.filter(recipient=self.other_employee).exists()
        )

    def test_employee_location_creation_notifies_admin_only(self):
        self.client.force_login(self.employee)
        response = self.client.post(
            reverse("core:creer_location"),
            {
                "client": self.client_record.pk,
                "agence": self.agence.pk,
                "date_debut": self.today.isoformat(),
                "retour_prevue": (self.today + timedelta(days=2)).isoformat(),
                "caution": "15.00",
                "equipements": [self.equipement.pk],
            },
        )

        self.assertEqual(response.status_code, 302)
        notifications = Notification.objects.filter(event_type="location_created")
        self.assertSetEqual(
            set(notifications.values_list("recipient_id", flat=True)),
            {self.admin.pk},
        )
        self.assertEqual(notifications.first().agence, self.agence)
        self.assertFalse(
            Notification.objects.filter(recipient=self.employee).exists()
        )
        self.assertFalse(
            Notification.objects.filter(recipient=self.other_employee).exists()
        )

    def test_admin_action_notifies_only_target_agency_employees_and_other_admins(self):
        from .notifications import notify_location_event

        location = self.creer_location(self.today + timedelta(days=2))
        notify_location_event(
            location,
            self.admin,
            "location_cancelled",
            "Location annulée",
            "Annulation réalisée par l’administration.",
        )

        self.assertSetEqual(
            set(Notification.objects.values_list("recipient_id", flat=True)),
            {self.employee.pk},
        )
        self.assertFalse(
            Notification.objects.filter(recipient=self.admin).exists()
        )
        self.assertFalse(
            Notification.objects.filter(recipient=self.other_employee).exists()
        )


class LocationStatisticsTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="admin", email="admin@example.test", password="test-password"
        )
        self.agency_one = Agence.objects.create(
            nom="Agence Paris", ville="Paris", adresse="1 rue test"
        )
        self.agency_two = Agence.objects.create(
            nom="Agence Lyon", ville="Lyon", adresse="2 rue test"
        )
        self.category = Categorie.objects.create(nom="Informatique")
        self.laptop = Equipement.objects.create(
            reference="LAP-1",
            nom="Ordinateur",
            prix_journalier=Decimal("10.00"),
            categorie=self.category,
            agence=self.agency_one,
        )
        self.camera = Equipement.objects.create(
            reference="CAM-1",
            nom="Caméra",
            prix_journalier=Decimal("15.00"),
            categorie=self.category,
            agence=self.agency_two,
        )
        self.client_one = Client.objects.create(
            nom="Martin",
            prenom="Alice",
            email="alice@example.test",
            telephone="0102030405",
            agence=self.agency_one,
        )
        self.client_two = Client.objects.create(
            nom="Durand",
            prenom="Bob",
            email="bob@example.test",
            telephone="0102030406",
            agence=self.agency_two,
        )
        self.today = date(2026, 11, 10)
        self.client.force_login(self.admin)

    def creer_location(
        self,
        *,
        client,
        agency,
        start,
        due,
        returned=None,
        status="en_cours",
        equipment=None,
    ):
        location = Location.objects.create(
            client=client,
            agence=agency,
            employe=self.admin,
            statut=status,
            date_debut=start,
            retour_prevue=due,
            retour_reelle=returned,
            caution=Decimal("10.00"),
            montant_total=Decimal("20.00"),
        )
        if equipment:
            LocationEquipement.objects.create(
                location=location,
                equipement=equipment,
                prix_journalier_applique=equipment.prix_journalier,
            )
        return location

    def test_dashboard_revenue_includes_completed_rentals_across_agencies_only(self):
        returned = self.creer_location(
            client=self.client_one,
            agency=self.agency_one,
            start=date(2026, 11, 1),
            due=date(2026, 11, 3),
            returned=date(2026, 11, 5),
            status="terminee",
        )
        returned.montant_total = Decimal("100.00")
        returned.penalite_retard = Decimal("10.00")
        returned.save(update_fields=["montant_total", "penalite_retard"])

        other_agency = self.creer_location(
            client=self.client_two,
            agency=self.agency_two,
            start=date(2026, 11, 1),
            due=date(2026, 11, 3),
            returned=date(2026, 11, 3),
            status="terminee",
        )
        other_agency.montant_total = Decimal("50.00")
        other_agency.save(update_fields=["montant_total"])

        self.creer_location(
            client=self.client_one,
            agency=self.agency_one,
            start=date(2026, 11, 1),
            due=date(2026, 11, 3),
            status="en_cours",
        )
        self.creer_location(
            client=self.client_one,
            agency=self.agency_one,
            start=date(2026, 11, 1),
            due=date(2026, 11, 3),
            status="annulee",
        )

        response = self.client.get(reverse("core:dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["chiffre_affaires"], Decimal("160.00"))

    def test_dashboard_revenue_for_employee_is_limited_to_their_agency(self):
        own_agency = self.creer_location(
            client=self.client_one,
            agency=self.agency_one,
            start=date(2026, 11, 1),
            due=date(2026, 11, 3),
            returned=date(2026, 11, 3),
            status="terminee",
        )
        own_agency.montant_total = Decimal("100.00")
        own_agency.save(update_fields=["montant_total"])

        other_agency = self.creer_location(
            client=self.client_two,
            agency=self.agency_two,
            start=date(2026, 11, 1),
            due=date(2026, 11, 3),
            returned=date(2026, 11, 3),
            status="terminee",
        )
        other_agency.montant_total = Decimal("500.00")
        other_agency.save(update_fields=["montant_total"])

        employee = User.objects.create_user(
            username="finance_employee", password="test-password"
        )
        ProfilEmploye.objects.create(user=employee, agence=self.agency_one)
        self.client.force_login(employee)

        response = self.client.get(reverse("core:dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["chiffre_affaires"], Decimal("100.00"))

    def test_finance_report_filters_metrics_and_generates_pdf(self):
        self.admin.first_name = "Finance"
        self.admin.last_name = "Admin"
        self.admin.save(update_fields=["first_name", "last_name"])

        returned = self.creer_location(
            client=self.client_one,
            agency=self.agency_one,
            start=date(2026, 11, 1),
            due=date(2026, 11, 3),
            returned=date(2026, 11, 5),
            status="terminee",
            equipment=self.laptop,
        )
        returned.montant_total = Decimal("100.00")
        returned.penalite_retard = Decimal("20.00")
        returned.caution = Decimal("50.00")
        returned.save(
            update_fields=["montant_total", "penalite_retard", "caution"]
        )

        on_time = self.creer_location(
            client=self.client_one,
            agency=self.agency_one,
            start=date(2026, 11, 1),
            due=date(2026, 11, 7),
            returned=date(2026, 11, 7),
            status="terminee",
        )
        on_time.montant_total = Decimal("10.00")
        on_time.caution = Decimal("10.00")
        on_time.save(update_fields=["montant_total", "caution"])

        other_agency = self.creer_location(
            client=self.client_two,
            agency=self.agency_two,
            start=date(2026, 10, 20),
            due=date(2026, 10, 22),
            returned=date(2026, 10, 22),
            status="terminee",
        )
        other_agency.montant_total = Decimal("500.00")
        other_agency.save(update_fields=["montant_total"])

        overdue = self.creer_location(
            client=self.client_one,
            agency=self.agency_one,
            start=date(2026, 11, 1),
            due=date(2026, 11, 8),
        )
        overdue.montant_total = Decimal("100.00")
        overdue.caution = Decimal("50.00")
        overdue.save(update_fields=["montant_total", "caution"])

        cancelled = self.creer_location(
            client=self.client_one,
            agency=self.agency_one,
            start=date(2026, 11, 1),
            due=date(2026, 11, 3),
            status="annulee",
        )
        cancelled.montant_total = Decimal("900.00")
        cancelled.save(update_fields=["montant_total"])

        filters = {
            "date_debut": "2026-11-01",
            "date_fin": "2026-11-10",
            "agence": self.agency_one.pk,
        }
        with patch("core.views.timezone.localdate", return_value=self.today):
            response = self.client.get(reverse("core:finances"), filters)

        self.assertEqual(response.status_code, 200)
        stats = response.context["stats"]
        self.assertEqual(stats["chiffre_affaires"], Decimal("130.00"))
        self.assertEqual(stats["montant_en_attente"], Decimal("120.00"))
        self.assertEqual(stats["penalites_generees"], Decimal("20.00"))
        self.assertEqual(stats["penalites_en_attente"], Decimal("20.00"))
        self.assertEqual(stats["cautions_a_restituer"], Decimal("40.00"))
        self.assertEqual(
            stats["cautions_a_restituer_sans_retard"], Decimal("10.00")
        )
        self.assertEqual(stats["cautions_retenues"], Decimal("20.00"))
        self.assertEqual(
            stats["revenus_par_agence"],
            [{"label": "Agence Paris", "amount": Decimal("130.00")}],
        )
        self.assertEqual(
            stats["revenus_par_client"],
            [{"label": "Alice Martin", "amount": Decimal("130.00")}],
        )
        self.assertEqual(
            stats["revenus_par_equipement"],
            [{"label": "Ordinateur (LAP-1)", "amount": Decimal("20.00")}],
        )
        self.assertContains(response, "Finances")
        self.assertContains(response, "Télécharger le rapport PDF")

        with patch(
            "core.views._financial_pdf_response",
            wraps=_financial_pdf_response,
        ) as pdf_generator:
            with patch("core.views.timezone.localdate", return_value=self.today):
                pdf_response = self.client.get(
                    reverse("core:finances"), {**filters, "format": "pdf"}
                )
        self.assertEqual(pdf_response.status_code, 200)
        self.assertEqual(pdf_response["Content-Type"], "application/pdf")
        self.assertTrue(pdf_response.content.startswith(b"%PDF"))
        self.assertEqual(
            pdf_generator.call_args.kwargs["initiated_by"], "Finance Admin"
        )
        self.assertIn(
            'filename="rapport-financier-2026-11-10-agence-paris.pdf"',
            pdf_response["Content-Disposition"],
        )

        with patch("core.views.timezone.localdate", return_value=self.today):
            central_pdf = self.client.get(
                reverse("core:finances"),
                {
                    "date_debut": filters["date_debut"],
                    "date_fin": filters["date_fin"],
                    "format": "pdf",
                },
            )
        self.assertIn(
            'filename="rapport-financier-2026-11-10-centrale.pdf"',
            central_pdf["Content-Disposition"],
        )

    def test_finance_report_invalid_filters_show_error_instead_of_pdf(self):
        response = self.client.get(
            reverse("core:finances"),
            {"date_debut": "not-a-date", "format": "pdf"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/html; charset=utf-8")
        self.assertContains(response, "période financière est invalide")
        self.assertEqual(
            response.context["stats"]["chiffre_affaires"], Decimal("0.00")
        )

    def test_finance_report_for_employee_cannot_show_other_agency_data(self):
        own_agency = self.creer_location(
            client=self.client_one,
            agency=self.agency_one,
            start=date(2026, 11, 1),
            due=date(2026, 11, 3),
            returned=date(2026, 11, 3),
            status="terminee",
        )
        own_agency.montant_total = Decimal("100.00")
        own_agency.save(update_fields=["montant_total"])

        other_agency = self.creer_location(
            client=self.client_two,
            agency=self.agency_two,
            start=date(2026, 11, 1),
            due=date(2026, 11, 3),
            returned=date(2026, 11, 3),
            status="terminee",
        )
        other_agency.montant_total = Decimal("500.00")
        other_agency.save(update_fields=["montant_total"])

        employee = User.objects.create_user(
            username="finance_page_employee", password="test-password"
        )
        ProfilEmploye.objects.create(user=employee, agence=self.agency_one)
        self.client.force_login(employee)

        response = self.client.get(
            reverse("core:finances"),
            {"agence": self.agency_two.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["stats"]["chiffre_affaires"], Decimal("100.00")
        )
        self.assertEqual(
            response.context["stats"]["revenus_par_agence"],
            [{"label": "Agence Paris", "amount": Decimal("100.00")}],
        )
        self.assertNotContains(response, "Agence Lyon")

    def test_statistics_aggregate_locations_equipment_clients_and_late_returns(self):
        self.creer_location(
            client=self.client_one,
            agency=self.agency_one,
            start=date(2026, 11, 1),
            due=date(2026, 11, 3),
            returned=date(2026, 11, 5),
            status="terminee",
            equipment=self.laptop,
        )
        self.creer_location(
            client=self.client_one,
            agency=self.agency_one,
            start=date(2026, 11, 2),
            due=date(2026, 11, 20),
            status="en_cours",
            equipment=self.laptop,
        )
        self.creer_location(
            client=self.client_two,
            agency=self.agency_two,
            start=date(2026, 10, 4),
            due=date(2026, 10, 5),
            returned=date(2026, 10, 8),
            status="terminee",
            equipment=self.camera,
        )
        self.creer_location(
            client=self.client_one,
            agency=self.agency_one,
            start=date(2026, 11, 3),
            due=date(2026, 11, 9),
            status="en_cours",
            equipment=self.laptop,
        )

        with patch("core.views.timezone.localdate", return_value=self.today):
            response = self.client.get(
                reverse("core:statistiques_locations"),
                {"periode": "tout"},
            )

        self.assertEqual(response.status_code, 200)
        stats = response.context["stats"]
        self.assertEqual(stats["total_locations"], 4)
        self.assertEqual(stats["current_overdue"], 1)
        self.assertEqual(stats["monthly_labels"], ["10/2026", "11/2026"])
        self.assertEqual(stats["monthly_values"], [1, 3])
        self.assertEqual(stats["equipment_labels"][0], "Ordinateur (Informatique)")
        self.assertEqual(stats["equipment_values"][0], 3)
        self.assertEqual(stats["client_labels"][0], "Alice Martin")
        self.assertEqual(stats["client_values"][0], 3)
        self.assertEqual(stats["agency_labels"], ["Agence Paris", "Agence Lyon"])
        self.assertEqual(stats["agency_values"], [3, 1])
        self.assertEqual(stats["late_values"], [1, 1])

    def test_employee_statistics_are_limited_to_their_agency(self):
        self.creer_location(
            client=self.client_one,
            agency=self.agency_one,
            start=date(2026, 11, 2),
            due=date(2026, 11, 4),
            equipment=self.laptop,
        )
        self.creer_location(
            client=self.client_two,
            agency=self.agency_two,
            start=date(2026, 11, 3),
            due=date(2026, 11, 5),
            equipment=self.camera,
        )
        employee = User.objects.create_user(
            username="employee", password="test-password"
        )
        ProfilEmploye.objects.create(user=employee, agence=self.agency_one)
        self.client.force_login(employee)

        response = self.client.get(
            reverse("core:statistiques_locations"),
            {"periode": "tout", "agence": self.agency_two.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["stats"]["total_locations"], 1)
        self.assertEqual(response.context["stats"]["agency_labels"], [])
        self.assertEqual(response.context["stats"]["client_labels"], ["Alice Martin"])
        self.assertNotContains(response, "Agence Lyon")
        self.assertNotContains(response, 'name="agence"')

    def test_admin_can_filter_by_agency_and_status_and_page_renders_charts(self):
        active = self.creer_location(
            client=self.client_one,
            agency=self.agency_one,
            start=date(2026, 11, 2),
            due=date(2026, 11, 20),
            equipment=self.laptop,
        )
        self.creer_location(
            client=self.client_one,
            agency=self.agency_one,
            start=date(2026, 11, 3),
            due=date(2026, 11, 4),
            returned=date(2026, 11, 6),
            status="terminee",
            equipment=self.laptop,
        )

        with patch("core.views.timezone.localdate", return_value=self.today):
            response = self.client.get(
                reverse("core:statistiques_locations"),
                {
                    "periode": "tout",
                    "agence": self.agency_one.pk,
                    "statut": "en_cours",
                },
            )

        self.assertEqual(response.context["stats"]["total_locations"], 1)
        self.assertEqual(response.context["stats"]["agency_labels"], [])
        self.assertEqual(response.context["status_filter"], "en_cours")
        self.assertContains(response, "Statistiques des locations")
        self.assertContains(response, "Équipements les plus loués")
        self.assertContains(response, "Clients les plus réguliers")
        self.assertContains(response, "Retours effectués en retard")
        self.assertContains(response, f"Agence Paris")
        self.assertEqual(active.statut, "en_cours")

    def test_invalid_custom_date_range_shows_error_without_crashing(self):
        self.creer_location(
            client=self.client_one,
            agency=self.agency_one,
            start=date(2026, 11, 2),
            due=date(2026, 11, 4),
            returned=date(2026, 11, 6),
            status="terminee",
            equipment=self.laptop,
        )
        with patch("core.views.timezone.localdate", return_value=self.today):
            response = self.client.get(
                reverse("core:statistiques_locations"),
                {
                    "periode": "personnalisee",
                    "date_debut": "2026-11-15",
                    "date_fin": "2026-11-01",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["stats"]["total_locations"], 0)
        self.assertEqual(response.context["stats"]["late_values"], [0])
        self.assertContains(response, "période personnalisée est invalide")
