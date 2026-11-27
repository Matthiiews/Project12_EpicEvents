import contextlib
import io
from unittest import mock

from django.test import SimpleTestCase

from cli.utils_custom_command import EpicEventsCommand


class ChoiceInputTests(SimpleTestCase):
    """
    Tests de l'invite à choix unique de cli/utils_custom_command.

    Les helpers lisent le clavier par input() et écrivent par print() :
    on remplace donc builtins.input par une liste de réponses, et
    redirect_stdout est le seul moyen de lire leurs messages.

    Aucun accès à la base ici, d'où SimpleTestCase.
    """

    def ask(self, options, *reponses):
        with mock.patch("builtins.input", side_effect=reponses):
            with contextlib.redirect_stdout(io.StringIO()) as sortie:
                valeur = EpicEventsCommand.choice_str_input(
                    options, "Votre choix")

        return valeur, sortie.getvalue()

    def test_a_valid_choice_is_returned_without_a_message(self):
        valeur, sortie = self.ask(("A", "D"), "A")

        self.assertEqual(valeur, "A")
        self.assertNotIn("Invalid choice", sortie)

    def test_an_invalid_choice_is_announced_then_asked_again(self):
        """
        La récursion précédente redemandait sans rien dire : l'invite
        revenait à l'identique et l'utilisateur ignorait pourquoi.
        """
        valeur, sortie = self.ask(("A", "D"), "X", "D")

        self.assertEqual(valeur, "D")
        self.assertIn("Invalid choice", sortie)


class MultipleChoiceInputTests(SimpleTestCase):
    """Tests de l'invite à choix multiples."""

    def ask(self, options, *reponses):
        with mock.patch("builtins.input", side_effect=reponses):
            with contextlib.redirect_stdout(io.StringIO()) as sortie:
                valeurs = EpicEventsCommand.multiple_choice_str_input(
                    options, "Votre choix")

        return valeurs, sortie.getvalue()

    def test_several_letters_are_all_returned(self):
        valeurs, _ = self.ask(("E", "F", "L"), "EL")

        self.assertEqual(valeurs, ["E", "L"])

    def test_an_unknown_letter_no_longer_passes_in_silence(self):
        """
        Le cœur du bug : la saisie était parcourue caractère par
        caractère et les inconnus jetés sans un mot. « EX » rendait
        ["E"] et « XYZ » une liste vide ; la commande continuait avec
        une sélection amputée, voire nulle.
        """
        valeurs, sortie = self.ask(("E", "F", "L"), "EX", "EL")

        self.assertEqual(valeurs, ["E", "L"])
        self.assertIn("Invalid choice", sortie)

    def test_a_fully_invalid_entry_is_refused(self):
        valeurs, sortie = self.ask(("E", "F", "L"), "XYZ", "F")

        self.assertEqual(valeurs, ["F"])
        self.assertIn("Invalid choice", sortie)

    def test_a_repeated_letter_is_kept_once(self):
        """
        « EEL » faisait passer deux fois le même champ à order_by().
        """
        valeurs, _ = self.ask(("E", "F", "L"), "EEL")

        self.assertEqual(valeurs, ["E", "L"])

    def test_spaces_between_letters_are_ignored(self):
        valeurs, _ = self.ask(("E", "F", "L"), "E L")

        self.assertEqual(valeurs, ["E", "L"])
