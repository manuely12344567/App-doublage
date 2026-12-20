# Spike A : capture d’onglet et écho local

Prototype expérimental, distinct de l’application finale. Il ne traduit pas et ne mesure **pas** encore la latence audio de bout en bout. Aucun résultat de performance n'est validé.

## Installation et exécution sur Windows 11

1. Installer Python 3.10 ou plus récent. Dans PowerShell à la racine du dépôt :
   ```powershell
   py -m venv .venv
   .\.venv\Scripts\python -m pip install -r scripts/spike-a/requirements.txt
   ```
2. Dans `chrome://extensions` ou `edge://extensions`, activer le mode développeur, choisir « Charger l’extension non empaquetée » et sélectionner `apps/extension/spike-a`. Copier son ID. Refaire séparément pour chaque navigateur : l'ID peut différer.
3. Démarrer le serveur (remplacer l'ID par celui affiché) :
   ```powershell
   .\.venv\Scripts\python scripts/spike-a/server.py --extension-id ID_DE_L_EXTENSION
   ```
4. Ouvrir une vidéo autorisée, mettre un casque et régler le volume bas. Depuis l'onglet vidéo, ouvrir l'extension, saisir le jeton affiché dans le terminal, puis cliquer sur Démarrer. Le flux capturé revient avec un délai ; en cas de problème, cliquer sur Arrêter. Ne pas utiliser des enceintes à proximité d'un microphone actif.
5. Ouvrir les outils de développement du document offscreen depuis la page des extensions. La console affiche toutes les 10 secondes `metrics` avec médiane, p95 et maximum de l'aller-retour WebSocket de chaque trame. Les séquences manquantes/désordonnées et congestions sont signalées. L'arrêt du serveur affiche le nombre de trames et la durée de session. Ces journaux ne contiennent pas de son.

Tester 10 minutes sans interruption pour chaque navigateur, noter machine, version, charge, mesures et erreurs. Une mesure locale aller-retour inférieure à 50 ms est un critère du spike, pas une garantie. Les métriques ne comprennent ni la capture, ni le tampon de lecture, ni la latence acoustique ; elles ne prouvent pas l'objectif de 2 à 4 secondes. Les sessions longues et la latence audio réelle restent à instrumenter. Le rééchantillonnage linéaire du prototype n'est pas filtré contre le repliement spectral et n'est pas un choix de production.

## Sécurité et limites

Serveur lié à `127.0.0.1`, jeton aléatoire en mémoire, vérification de l'origine exacte de l'extension, taille de trame limitée. Appairage manuel temporaire : Native Messaging, gestion de session finale et contrôle d'accès complet restent à concevoir. Le jeton est visible dans le terminal local ; ne pas le partager. L'audio n'est pas écrit sur disque. Le son renvoyé sort du document offscreen, pas de l'onglet capturé ; le mode loopback système n'est pas implémenté. Les protections des contenus ne sont pas contournées.

## Tests automatisés

Après installation des dépendances, depuis la racine :

```powershell
.\.venv\Scripts\python -m unittest discover -s scripts/spike-a/tests -v
```

Ces tests couvrent l'écho, les refus d'origine et de jeton et les trames mal formées. Ils ne remplacent pas les tests de capture et de lecture dans Chrome et Edge sous Windows. Pour lancer le serveur avec le script PowerShell fourni :

```powershell
.\scripts\spike-a\demarrer.ps1 -ExtensionId ID_DE_L_EXTENSION
```

Si la politique PowerShell bloque les scripts, utiliser directement la commande Python de la section précédente ; aucune modification de la politique n'est nécessaire.
