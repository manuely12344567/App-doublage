# Contexte et protocole de mesure des spikes

## Configuration cible communiquée

- Windows 11, 8 Go de RAM, sans GPU dédié.
- Chrome et Edge ; vidéos enregistrées et directs.
- Traduction dans les deux sens : anglais vers français et français vers anglais.
- Voix naturelle, masculine ou féminine selon le locuteur si possible ; conservation du timbre souhaitable, non garantie.
- Traitement local par défaut ; aucune conservation audio par défaut.

La latence cible de 2 à 4 secondes n'est pas validée sur cette machine. L'identification automatique du genre et la conservation du timbre ne sont ni garanties ni nécessaires au premier spike ; prévoir une sélection manuelle et évaluer les coûts, le consentement et les licences avant toute fonctionnalité de clonage vocal.

## Spike A — capture d'onglet et aller-retour

Objectif : vérifier la capture d'un onglet Chrome puis Edge, l'envoi PCM local et le retour audio, sans capture du son de retour. Mesurer la latence de transport aller-retour séparément de la latence audio totale : elles ne sont pas interchangeables.

Procédure à finaliser avec l'implémentation : relever la version du navigateur et de Windows, le processeur, le taux d'échantillonnage et la taille des trames ; enregistrer les horodatages et numéros de séquence sans enregistrer d'audio ; compter pertes, désordre et interruptions. Rapporter médiane, p95 et maximum, ainsi que la durée continue. Tester au moins 10 minutes sur chaque navigateur et une session de 60 minutes lors de la validation d'intégration. La mesure locale de transport doit rester inférieure à 50 ms selon le critère du document de référence. Noter les méthodes de mesure, le nombre d'échantillons et les limites.

Ne pas utiliser de capture système pour contourner un échec de capture d'onglet. La capture loopback système ne doit pas démarrer sans exclusion démontrée du processus de lecture. Les contenus protégés ne doivent pas être contournés.

## État

Aucun spike exécuté et aucune performance validée. Les essais navigateur et audio Windows nécessitent une machine Windows réelle. Les spikes B à D et les décisions de modèles attendent les résultats précédents.
