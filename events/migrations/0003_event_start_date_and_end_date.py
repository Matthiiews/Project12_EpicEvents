import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):
    """
    Renomme 'date' en 'start_date' et ajoute 'end_date'.

    makemigrations n'a pas proposé le renommage : il ne le détecte que si
    la définition du champ est par ailleurs inchangée, et le verbose_name
    a changé en même temps que le nom. La migration générée supprimait la
    colonne pour en créer une autre, ce qui aurait perdu toutes les dates
    des événements existants.
    """

    dependencies = [
        ("events", "0002_alter_event_employee"),
    ]

    operations = [
        migrations.RenameField(
            model_name="event",
            old_name="date",
            new_name="start_date",
        ),
        migrations.AlterField(
            model_name="event",
            name="start_date",
            field=models.DateTimeField(
                default=django.utils.timezone.now,
                verbose_name="start date of event",
            ),
        ),
        migrations.AddField(
            model_name="event",
            name="end_date",
            field=models.DateTimeField(
                blank=True, null=True, verbose_name="end date of event"
            ),
        ),
    ]