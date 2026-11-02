# Plan de refactorisation des API RH

## Objectifs et règles de migration

- Organiser les points d'entrée sous `hrms.api.<domaine>.<action>` et réduire `hrms.api` et `hrms.api.dokosrh` à des façades de compatibilité pendant la migration.
- Séparer les adaptateurs HTTP, les règles métier, les requêtes et les politiques d'accès quand leur complexité le justifie. Éviter les dépendances circulaires entre domaines.
- Préserver signatures, décorateurs Frappe, droits, formats des réponses, erreurs et transactions, sauf changement explicitement testé et documenté.
- Migrer les consommateurs internes vers les chemins canoniques par lots ; conserver les anciens chemins pour les clients externes jusqu'à leur inventaire et une décision de suppression.
- Faire un commit autonome par lot, avec tests ciblés et bilan des risques. Les modifications de sécurité fonctionnelles font l'objet de commits distincts des déplacements.

## Étapes

1. **Cartographier les contrats** : recenser méthodes exposées, verbes HTTP, appelants (applications, hooks et intégrations), signatures, réponses et règles d'accès. Vérifier notamment `get_job_openings`, l'exposition de `get_manager_summary`, l'appel à `get_applicant_onboarding` et la collecte des tests de documents au niveau module.
2. **Établir le socle** : tester les anciens et nouveaux chemins Frappe, les profils salarié/manager/RH/administrateur, les refus hors périmètre et les réponses ; isoler les fixtures communes. Corriger les tests non collectés après confirmation du lanceur.
3. **Migrer les services transversaux simples** : traductions, session et configuration. Garder les façades existantes, migrer les clients internes et vérifier les deux chemins.
4. **Extraire les politiques d'accès** : distinguer visibilité des employés, approbation, accès aux documents, frais et gestion des rôles. Documenter chaque contournement de permissions et tester les autorisations au niveau de la ligne.
5. **Migrer les domaines** : salariés et organigramme ; congés ; présence et planning ; demandes et approbations ; frais et justificatifs ; documents salariés ; formation ; recrutement ; performance, compétences et talents. Pour chaque lot, déplacer les requêtes et règles associées, puis mettre à jour les consommateurs.
6. **Isoler les formulaires et documents génériques** : regrouper listes autorisées, métadonnées, sérialisation, écriture des champs et des enfants, contrôle de concurrence et paramètres. Tester les permissions par document et par champ.
7. **Décomposer les agrégations et tableaux de bord** : répartir les indicateurs par domaine, mesurer les requêtes et supprimer les requêtes répétées dans les boucles. Remplacer le SQL brut par les outils autorisés lorsque le comportement est couvert.
8. **Harmoniser les contrats** : valider entrées, bornes de pagination et verbes HTTP ; clarifier les erreurs et supprimer les captures trop larges lorsque leur comportement est couvert. Traiter les changements de comportement séparément.
9. **Finaliser** : exécuter les tests ciblés puis les suites d'intégration pertinentes, contrôler les chemins encore utilisés et documenter la compatibilité. Ne retirer une ancienne route qu'après identification des consommateurs et validation de la stratégie de migration.

## Validation par lot

Tester les chemins historique et canonique, leurs réponses et leurs autorisations ; vérifier les mutations et les retours arrière en cas d'échec ; lancer les tests Frappe sur un site de test disponible ainsi que les contrôles statiques appropriés. Signaler explicitement toute validation impossible.

## Tests des justificatifs

Sur la copie de `hrms.dev`, `hrms.tests.test_fe12_expense_claims` a réussi une première fois (34 tests), puis une exécution répétée a échoué dès le deuxième test avec `PermissionError: You do not have permission to access this file` lors de la création d'un justificatif privé. L'échec se reproduit avec le code API inchangé. Avant d'extraire les notes de frais, rendre ces tests reproductibles sur une copie isolée et vérifier la gestion des fichiers existants et des permissions ; conserver la couverture des transactions et des justificatifs.

La fixture crée désormais un contenu distinct pour chaque justificatif, évitant la déduplication de fichiers privés entre tests et entre exécutions. La suite a réussi deux fois de suite sur la base de test isolée (34 tests par passage).
