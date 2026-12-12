from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.contrib.auth.models import User

from core.models import (
    Agence,
    Categorie,
    Client,
    Equipement,
    Location,
    LocationEquipement,
    Notification,
    ProfilEmploye,
    ProlongationLocation,
)


AGENCY_NAMES = ("UI Test - Paris", "UI Test - Lyon")
CATEGORY_NAMES = ("UI Test - Informatique", "UI Test - Audiovisuel")
USERNAMES = ("ui_admin", "ui_employee_a", "ui_employee_b")
CLIENT_EMAILS = (
    "ui.alice@example.test",
    "ui.bob@example.test",
    "ui.chloe@example.test",
)
EQUIPMENT_REFERENCES = (
    "UI-A-LAPTOP-001",
    "UI-A-CAMERA-001",
    "UI-A-PROJECTOR-001",
    "UI-A-TABLET-001",
    "UI-A-MONITOR-001",
    "UI-A-HEADSET-001",
    "UI-B-LAPTOP-001",
    "UI-B-CAMERA-001",
    "UI-B-CAMCORDER-001",
)


class Command(BaseCommand):
    help = "Recrée les données fictives réservées aux tests UI RentTech."

    def add_arguments(self, parser):
        parser.add_argument(
            "--pagination-only",
            action="store_true",
            help="Ajoute les équipements de pagination sans supprimer les données existantes.",
        )

    def handle(self, *args, **options):
        database = settings.DATABASES["default"]
        if (
            database["NAME"] != "renttech_test"
            or database["HOST"] not in {"db-test", "127.0.0.1"}
        ):
            raise CommandError(
                "Refus de modifier une base autre que la base UI de test."
            )

        if options["pagination_only"]:
            with transaction.atomic():
                self._create_pagination_equipment()
            self.stdout.write(
                self.style.SUCCESS(
                    "Ajout des équipements de pagination terminé. "
                    "Les données existantes ont été conservées."
                )
            )
            return

        with transaction.atomic():
            self._delete_ui_fixtures()
            self._create_ui_fixtures()

        self.stdout.write(
            self.style.SUCCESS(
                "Données UI recréées. Comptes: ui_admin, ui_employee_a, "
                "ui_employee_b. Mot de passe: "
                f"{settings.UI_TEST_PASSWORD}"
            )
        )

    def _delete_ui_fixtures(self):
        Location.objects.filter(agence__nom__in=AGENCY_NAMES).delete()
        Client.objects.filter(email__in=CLIENT_EMAILS).delete()
        Equipement.objects.filter(reference__in=EQUIPMENT_REFERENCES).delete()
        ProlongationLocation.objects.filter(
            location__agence__nom__in=AGENCY_NAMES
        ).delete()
        Notification.objects.filter(
            recipient__username__in=USERNAMES
        ).delete()
        Notification.objects.filter(actor__username__in=USERNAMES).delete()
        ProfilEmploye.objects.filter(user__username__in=USERNAMES).delete()
        User.objects.filter(username__in=USERNAMES).delete()
        Agence.objects.filter(nom__in=AGENCY_NAMES).delete()
        Categorie.objects.filter(nom__in=CATEGORY_NAMES).delete()

    def _create_ui_fixtures(self):
        paris = Agence.objects.create(
            nom=AGENCY_NAMES[0],
            ville="Paris",
            adresse="1 rue des Tests",
        )
        lyon = Agence.objects.create(
            nom=AGENCY_NAMES[1],
            ville="Lyon",
            adresse="2 rue des Tests",
        )
        informatique = Categorie.objects.create(
            nom=CATEGORY_NAMES[0],
            description="Materiel informatique fictif pour les tests UI.",
        )
        audiovisuel = Categorie.objects.create(
            nom=CATEGORY_NAMES[1],
            description="Materiel audiovisuel fictif pour les tests UI.",
        )

        admin = User.objects.create_superuser(
            username="ui_admin",
            email="ui.admin@example.test",
            password=settings.UI_TEST_PASSWORD,
        )
        employee_a = self._create_employee(
            "ui_employee_a", "ui.employee.a@example.test", paris
        )
        employee_b = self._create_employee(
            "ui_employee_b", "ui.employee.b@example.test", lyon
        )

        clients = {
            "alice": self._create_client(
                "Alice",
                "Exemple",
                CLIENT_EMAILS[0],
                "0000000001",
                paris,
            ),
            "bob": self._create_client(
                "Bob",
                "Exemple",
                CLIENT_EMAILS[1],
                "0000000002",
                paris,
            ),
            "chloe": self._create_client(
                "Chloe",
                "Exemple",
                CLIENT_EMAILS[2],
                "0000000003",
                lyon,
            ),
        }

        equipment = {
            "laptop_a": self._create_equipment(
                "UI-A-LAPTOP-001",
                "Ordinateur portable UI Paris",
                "25.00",
                "disponible",
                informatique,
                paris,
            ),
            "camera_a": self._create_equipment(
                "UI-A-CAMERA-001",
                "Camera UI Paris",
                "40.00",
                "maintenance",
                audiovisuel,
                paris,
            ),
            "projector_a": self._create_equipment(
                "UI-A-PROJECTOR-001",
                "Projecteur UI Paris",
                "20.00",
                "loue",
                audiovisuel,
                paris,
            ),
            "tablet_a": self._create_equipment(
                "UI-A-TABLET-001",
                "Tablette UI Paris",
                "8.00",
                "loue",
                informatique,
                paris,
            ),
            "monitor_a": self._create_equipment(
                "UI-A-MONITOR-001",
                "Ecran UI Paris",
                "10.00",
                "loue",
                informatique,
                paris,
            ),
            "headset_a": self._create_equipment(
                "UI-A-HEADSET-001",
                "Casque UI Paris",
                "5.00",
                "loue",
                audiovisuel,
                paris,
            ),
            "laptop_b": self._create_equipment(
                "UI-B-LAPTOP-001",
                "Ordinateur portable UI Lyon",
                "30.00",
                "disponible",
                informatique,
                lyon,
            ),
            "camera_b": self._create_equipment(
                "UI-B-CAMERA-001",
                "Camera UI Lyon",
                "35.00",
                "disponible",
                audiovisuel,
                lyon,
            ),
            "camcorder_b": self._create_equipment(
                "UI-B-CAMCORDER-001",
                "Camescope UI Lyon",
                "15.00",
                "disponible",
                audiovisuel,
                lyon,
            ),
        }
        self._create_pagination_equipment(
            paris=paris,
            lyon=lyon,
            informatique=informatique,
            audiovisuel=audiovisuel,
        )

        today = timezone.localdate()
        active_return = self._create_rental(
            client=clients["alice"],
            agency=paris,
            employee=employee_a,
            equipment=equipment["projector_a"],
            start=today,
            due=today + timedelta(days=5),
            status="en_cours",
            daily_rate=Decimal("20.00"),
        )
        active_cancel = self._create_rental(
            client=clients["bob"],
            agency=paris,
            employee=employee_a,
            equipment=equipment["headset_a"],
            start=today,
            due=today + timedelta(days=3),
            status="en_cours",
            daily_rate=Decimal("5.00"),
        )
        Location.objects.filter(pk=active_cancel.pk).update(
            date_creation=timezone.now() - timedelta(hours=23)
        )
        active_extension = self._create_rental(
            client=clients["alice"],
            agency=paris,
            employee=employee_a,
            equipment=equipment["tablet_a"],
            start=today - timedelta(days=2),
            due=today + timedelta(days=5),
            status="etendue",
            daily_rate=Decimal("8.00"),
        )
        Location.objects.filter(pk=active_extension.pk).update(
            date_creation=timezone.now() - timedelta(days=2)
        )
        ProlongationLocation.objects.create(
            location=active_extension,
            ancienne_date=today + timedelta(days=2),
            nouvelle_date=today + timedelta(days=5),
            montant_supplementaire=Decimal("24.00"),
            employe=employee_a,
        )
        active_overdue = self._create_rental(
            client=clients["bob"],
            agency=paris,
            employee=employee_a,
            equipment=equipment["monitor_a"],
            start=today - timedelta(days=5),
            due=today - timedelta(days=1),
            status="en_cours",
            daily_rate=Decimal("10.00"),
            penalty=Decimal("4.00"),
        )

        self._create_rental(
            client=clients["chloe"],
            agency=lyon,
            employee=employee_b,
            equipment=equipment["camera_b"],
            start=today - timedelta(days=5),
            due=today - timedelta(days=2),
            returned=today - timedelta(days=1),
            status="terminee",
            daily_rate=Decimal("35.00"),
            penalty=Decimal("10.50"),
        )
        self._create_rental(
            client=clients["chloe"],
            agency=lyon,
            employee=employee_b,
            equipment=equipment["camcorder_b"],
            start=today,
            due=today + timedelta(days=3),
            status="annulee",
            daily_rate=Decimal("15.00"),
        )

        self._create_notification(
            employee_a,
            admin,
            paris,
            "location_created",
            "Nouvelle location de test",
            active_return,
            "ui-seed:location-created:employee-a",
        )
        self._create_notification(
            employee_a,
            admin,
            paris,
            "equipment_created",
            "Notification de test déjà lue",
            active_cancel,
            "ui-seed:equipment-created:employee-a",
            read=True,
        )
        self._create_notification(
            employee_b,
            admin,
            lyon,
            "location_created",
            "Notification de test agence Lyon",
            active_extension,
            "ui-seed:location-created:employee-b",
        )

    def _create_pagination_equipment(
        self,
        *,
        paris=None,
        lyon=None,
        informatique=None,
        audiovisuel=None,
    ):
        paris = paris or Agence.objects.filter(nom=AGENCY_NAMES[0]).first()
        lyon = lyon or Agence.objects.filter(nom=AGENCY_NAMES[1]).first()
        informatique = informatique or Categorie.objects.filter(
            nom=CATEGORY_NAMES[0]
        ).first()
        audiovisuel = audiovisuel or Categorie.objects.filter(
            nom=CATEGORY_NAMES[1]
        ).first()

        if not all((paris, lyon, informatique, audiovisuel)):
            raise CommandError(
                "Les agences et catégories UI doivent exister avant "
                "l'ajout des équipements de pagination."
            )

        for agency, prefix in ((paris, "UI-A-PAGINATION"), (lyon, "UI-B-PAGINATION")):
            for index in range(1, 11):
                reference = f"{prefix}-{index:03d}"
                category = informatique if index % 3 else audiovisuel
                status = (
                    "maintenance"
                    if index == 10
                    else "loue"
                    if index == 9
                    else "disponible"
                )
                Equipement.objects.get_or_create(
                    reference=reference,
                    defaults={
                        "nom": f"Equipement pagination {agency.ville} {index:02d}",
                        "prix_journalier": Decimal(str(12 + index)),
                        "statut": status,
                        "categorie": category,
                        "agence": agency,
                    },
                )

    def _create_employee(self, username, email, agency):
        employee = User.objects.create_user(
            username=username,
            email=email,
            password=settings.UI_TEST_PASSWORD,
            is_staff=False,
            is_superuser=False,
        )
        ProfilEmploye.objects.create(user=employee, agence=agency)
        return employee

    def _create_client(self, first_name, last_name, email, phone, agency):
        return Client.objects.create(
            prenom=first_name,
            nom=last_name,
            email=email,
            telephone=phone,
            agence=agency,
        )

    def _create_equipment(
        self, reference, name, daily_rate, status, category, agency
    ):
        return Equipement.objects.create(
            reference=reference,
            nom=name,
            prix_journalier=Decimal(daily_rate),
            statut=status,
            categorie=category,
            agence=agency,
        )

    def _create_rental(
        self,
        *,
        client,
        agency,
        employee,
        equipment,
        start,
        due,
        status,
        daily_rate,
        returned=None,
        penalty=Decimal("0.00"),
    ):
        duration_days = (due - start).days
        total = (daily_rate * duration_days).quantize(Decimal("0.01"))
        location = Location.objects.create(
            client=client,
            agence=agency,
            employe=employee,
            statut=status,
            date_debut=start,
            retour_prevue=due,
            retour_reelle=returned,
            caution=(total * Decimal("0.50")).quantize(Decimal("0.01")),
            montant_total=total,
            penalite_retard=penalty,
        )
        LocationEquipement.objects.create(
            location=location,
            equipement=equipment,
            prix_journalier_applique=daily_rate,
        )
        return location

    def _create_notification(
        self,
        recipient,
        actor,
        agency,
        event_type,
        title,
        location,
        event_key,
        *,
        read=False,
    ):
        Notification.objects.create(
            recipient=recipient,
            actor=actor,
            agence=agency,
            event_type=event_type,
            title=title,
            message=f"Notification fictive pour la location #{location.pk}.",
            target_url=reverse("core:detail_location", args=[location.pk]),
            event_key=event_key,
            read_at=timezone.now() if read else None,
        )