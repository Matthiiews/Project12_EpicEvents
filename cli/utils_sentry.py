import sentry_sdk


def log_action(message, actor, **context):
    """
    Envoie un événement d'information à Sentry, attribué à son auteur.

    Args:
        message (str): Le libellé de l'événement, tel qu'il apparaîtra
        dans Sentry.
        actor (User): L'utilisateur connecté à l'origine de l'action.
        **context: Données contextuelles jointes à l'événement.
    """

    with sentry_sdk.push_scope() as scope:
        scope.set_user({"email": actor.email})
        scope.set_tag("role", actor.employee_users.role)

        for key, value in context.items():
            scope.set_extra(key, value)

        sentry_sdk.capture_message(message, level="info")
