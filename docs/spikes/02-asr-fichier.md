# Spike B — première étape : transcription locale sur fichier

Cette étape prépare le banc d'essai CPU mais **n'est pas une transcription en flux** : elle traite un fichier complet, sans stabilisation « local agreement ». La capture d'onglet et l'interface ne sont pas reliées au moteur. Les critères du spike B ne sont donc pas encore remplis.

## Préparation Windows

Avec Python 3.10 à 3.12 (voir la compatibilité des versions de faster-whisper), depuis la racine du projet :

```powershell
py -m venv .venv
.\.venv\Scripts\python -m pip install -r engine/requirements.txt
```

Placer manuellement un modèle faster-whisper **au format CTranslate2** dans un dossier local. Le code ne télécharge aucun modèle. Son origine, sa licence et sa compatibilité doivent être vérifiées avant utilisation. Le fichier audio doit être un WAV non compressé, PCM 16 bits, mono, 16 kHz, d'une durée maximale de 10 minutes. Utiliser uniquement un extrait dont vous disposez des droits et ne contenant pas de données sensibles.

```powershell
.\.venv\Scripts\python -m engine.asr_file chemin\extrait.wav --model chemin\modele --language en
```

Pour le français, utiliser `--language fr`. Le résultat JSON s'affiche dans le terminal (ne pas le partager s'il est sensible). Il contient les segments et leurs positions, la durée audio, le temps d'inférence et le rapport temps d'inférence/durée audio. Le chargement du modèle n'est pas inclus dans ce temps. Aucun fichier audio ou texte n'est créé par l'outil ; Windows et les bibliothèques peuvent toutefois avoir leurs propres caches.

## Validation restante

- Vérifier les modèles et leurs licences, puis mesurer sur le PC cible avec des extraits représentatifs et les deux langues.
- Implémenter une vraie réception de flux, un VAD incrémental et la stabilisation des mots ; mesurer le délai de stabilisation, pas seulement la vitesse sur fichier.
- Vérifier les limites mémoire et la qualité sur la machine 8 Go ; un grand modèle peut ne pas tenir ou être trop lent.
- Raccorder uniquement après validation au contrat partagé, à l'extension et à l'interface ; ne pas déclarer le pipeline opérationnel avant test réel.

## Prototype de flux PCM

`python -m engine.streaming --model CHEMIN_DU_MODELE --language en` lit depuis l'entrée standard un flux PCM brut signé 16 bits little-endian, mono, 16 kHz. Il émet une ligne JSON `transcript.partial` à chaque passe et `transcript.final` à la fin d'une fenêtre (20 secondes maximum) ou à la fin du flux. `stable_delta` ne contient que des mots identiques sur deux passes consécutives ; `partial` peut changer. Si le modèle modifie des mots déjà confirmés, `conflict` est vrai : le texte final peut alors diverger de `stable` et ne doit pas être considéré comme stable. Ne pas enregistrer ou partager ces sorties sans le consentement approprié.

L'inférence est synchrone et réanalyse une fenêtre croissante. Sous charge, la lecture du flux peut prendre du retard ; ce prototype ne dispose ni d'une file bornée avec politique de perte, ni d'une gestion du temps réel. La coupure forcée à 20 secondes peut couper un mot. Le filtre VAD de faster-whisper n'est pas ici un VAD incrémental. Il n'y a pas encore de connexion à l'extension, de traduction, de TTS, ni de chronométrage du délai de stabilisation. Les durées du JSON sont des positions audio cumulées, **pas** une mesure de latence. Un vrai banc doit mesurer l'horloge murale et le délai de bout en bout sur la machine cible avant de conclure.
