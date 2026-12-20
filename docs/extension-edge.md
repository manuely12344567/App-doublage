# Extension de test pour Microsoft Edge

Microsoft Edge est le navigateur prioritaire. L'extension actuelle est un **prototype de capture**, pas l'extension de doublage finale : elle ne se connecte pas encore à l'application Windows ni aux modèles et ne traduit pas les vidéos. Elle nécessite un serveur Python de test séparé et renvoie simplement le son de l'onglet. Aucun test sur Edge Windows n'a encore validé sa compatibilité ou sa stabilité.

## Installer le prototype depuis l'artefact GitHub Actions

1. Télécharger `voix-edge-capture-test` depuis une exécution réussie du workflow Windows, puis décompresser l'archive. Elle contient `extension`, `serveur`, et ce guide.
2. Ouvrir `edge://extensions` dans Edge, activer **Mode développeur**, puis choisir **Charger l'extension décompressée**. Sélectionner le dossier `extension` de l'archive extraite, et copier l'ID affiché sur sa carte. Épingler l'extension à la barre d'outils si nécessaire.
3. Installer Python 3.10 ou supérieur si nécessaire. Ouvrir PowerShell dans le dossier extrait et exécuter :

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\python -m pip install -r serveur\requirements.txt
   .\.venv\Scripts\python serveur\server.py --extension-id ID_DE_L_EXTENSION
   ```

   Remplacer `ID_DE_L_EXTENSION` par l'ID copié, sans les caractères `<` et `>`. Le terminal affiche un jeton à garder privé. Laisser le serveur ouvert.
4. Ouvrir dans Edge une vidéo autorisée, mettre un casque et régler le volume bas. Depuis cet onglet, ouvrir l'extension **Voix — Test de capture Edge**, saisir le jeton et cliquer sur **Démarrer le test**. Le son capturé est renvoyé avec retard : il ne s'agit pas d'un doublage. Cliquer sur **Arrêter** pour finir, puis `Ctrl+C` dans le terminal pour arrêter le serveur.

Si la capture échoue, noter la version d'Edge et le message affiché. Les pages système du navigateur et certains contenus protégés peuvent ne pas être capturables ; ne pas chercher à contourner leurs protections. Ne jamais partager le jeton ou du contenu privé.

## Ce qui reste à faire

Appairage automatique sécurisé avec l'application, connexion au moteur, choix des langues, contrôle de volume et de ducking réel, gestion du cycle de vie Edge, publication éventuelle dans Microsoft Edge Add-ons, tests de stabilité et de sécurité. La procédure actuelle est réservée au développement et ne nécessite pas de compte développeur Edge.
