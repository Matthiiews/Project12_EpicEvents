from django.db import models
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from django.core.validators import MinValueValidator


class Event(models.Model):
    """
    Modèle représentant un événement.
    Ce modèle représente un événement avec divers attributs tels que contrat,
    employé, date de début et de fin, nom, lieu, max_guests et notes.

    - `contrat` (ForeignKey): Une clé étrangère vers le modèle Contract,
    représentant le contrat associé à l'événement.
    - `employé` (ForeignKey): Une clé étrangère vers le modèle Employee,
    représentant l'employé assigné à l'événement.
    - `start_date` (DateTimeField): La date et l'heure auxquelles l'événement commence.
    - `nom` (CharField): Le nom de l'événement.
    - `end_date` (DateTimeField): La date et l'heure auxquelles l'événement
    se termine. Facultative : les événements enregistrés avant l'ajout du
    champ n'en ont pas.
    - `lieu` (CharField): L'adresse où l'événement aura lieu.
    - `max_guests` (PositiveIntegerField): Le nombre maximum d'invités
    autorisés pour l'événement.
    - `notes` (TextField): Notes ou détails supplémentaires sur l'événement.

    La méthode `__str__` retourne une représentation sous forme de chaîne de
    caractères de l'événement, comprenant son nom et l'e-mail de l'employé
    associé.
    """

    DATE_FORMAT = "%d/%m/%Y"
    NO_SUPPORT = "-- no support assigned --"
    NO_END_DATE = "-- no and date --"

    contract = models.ForeignKey("contracts.Contract", on_delete=models.CASCADE,
                                 related_name="event_contract",
                                 verbose_name=_("contract for event"))
    employee = models.ForeignKey("accounts.Employee", on_delete=models.SET_NULL,
                                 null=True, blank=True,
                                 related_name="event_employees",
                                 verbose_name=_("employee for event"))
    start_date = models.DateTimeField(default=timezone.now,
                                      verbose_name=_("start date of event"))
    end_date = models.DateTimeField(null=True, blank=True,
                                    verbose_name=_("end date of event"))
    name = models.CharField(max_length=100, verbose_name=_("name of event"))
    location = models.CharField(max_length=200,
                                verbose_name=_("address of event"))
    max_guests = models.PositiveIntegerField(
        default=1, validators=[
            MinValueValidator(
                1,
                _(
                    "Impossible to create an event with the number of "
                    "guests less than 1 guest."))],
        verbose_name=_("number of guests"))
    notes = models.TextField(verbose_name=_("notes for the event"))

    @property
    def start_date_label(self):
        """
        Date de début au format d'affichage du projet.
        """
        return self.start_date.strftime(self.DATE_FORMAT)

    @property
    def end_date_label(self):
        """
        Date de fin, ou une mention explicite si elle n'est pas connue.

        Une date par défaut aurait inscrit une information fausse sur les
        événements créés avant l'ajout du champ ; NULL dit « on ne sait
        pas », ce qui est exact.
        """
        if self.end_date is None:
            return self.NO_END_DATE

        return self.end_date.strftime(self.DATE_FORMAT)

    @property
    def employee_label(self):
        """
        Nom et rôle du support, ou une mention explicite s'il n'y en a pas.
        """
        if self.employee is None:
            return self.NO_SUPPORT

        return f"{self.employee.get_full_name} ({self.employee.role})"

    @property
    def employee_email(self):
        """
        Adresse du support, ou une mention explicite s'il n'y en a pas.
        """
        if self.employee is None:
            return self.NO_SUPPORT

        return self.employee.user.email

    def __str__(self):
        """
        String representation of Event object.
        """
        return f"{self.name} ({self.employee_email})"
