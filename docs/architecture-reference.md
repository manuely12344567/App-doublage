# Architecture – App de doublage en direct (Windows + extension navigateur)

Document de référence pour l’agent de code. À lire en entier avant d’écrire la première ligne.

## 1. Objectif et contraintes

**Produit** : une application Windows (exécutable) couplée à une extension de navigateur (Chrome/Edge, puis Firefox) qui écoute l’audio de ce que l’utilisateur regarde, le transcrit, le traduit et le redit à voix synthétique (doublage) en quasi temps réel, tout en contrôlant finement l’audio qui sort de l’ordinateur.

**Contraintes non négociables**

- Traitement **100 % local** par défaut (aucun audio envoyé à un serveur). Modèles téléchargés par l’utilisateur depuis un catalogue intégré.
- Latence cible de bout en bout : **2 à 4 secondes** entre la parole originale et la voix doublée (à mesurer, pas à supposer).
- Fonctionne sur CPU seul (mode dégradé, modèles légers) et s’accélère avec un GPU si présent.
- Aucune boucle de rétroaction audio (le doublage ne doit jamais être recapturé).
- Interface propre, sobre, professionnelle, cohérente avec Windows 11.

## 2. Vue d’ensemble

```
[Onglet navigateur]
   │ chrome.tabCapture (flux audio de l'onglet)
   ▼
[Extension MV3]
   service worker  ─ coordination, état, raccourcis
   offscreen doc   ─ capture audio + WebSocket vers l'app
   content script  ─ infos vidéo (titre, currentTime, sous-titres, play/pause)
   popup           ─ interface minimale
   │  WebSocket 127.0.0.1 (jeton) : PCM 16 kHz mono + messages de contrôle
   ▼
[App Windows – Tauri 2]
   Shell (Rust)    ─ fenêtre, tray, raccourcis globaux, WebSocket, audio natif, gestion des modèles
   UI (React/TS)   ─ tableau de bord, modèles, audio, paramètres
   Moteur IA (sidecar Python, interface stable) :
      VAD → ASR en flux → Segmentation → Traduction → TTS → file de lecture
   Sortie audio (WASAPI) : voix doublée + mixage/ducking de l'original
```

**Pourquoi ce découpage**

- L’extension est le seul moyen propre de capturer **un onglet précis** et d’accéder au contexte de la vidéo (position, pause, sous-titres, langue de la page).
- L’app native est le seul endroit sensé pour l’inférence lourde, le catalogue de modèles, et le contrôle audio Windows (périphériques, volume par application).
- Un **mode de secours système** (capture WASAPI loopback, avec exclusion du processus de l’app) couvre les cas hors navigateur ou si la capture d’onglet échoue.

## 3. Choix techniques (et alternatives écartées)

| Brique | Choix | Raison | Alternative |
| --- | --- | --- | --- |
| Shell app | **Tauri 2** (Rust + WebView2) | Exécutable léger, natif Windows, tray, raccourcis globaux | Electron (plus lourd) |
| UI | **React + TypeScript + Vite**, Tailwind, shadcn/ui (Radix), lucide-react | Rendu pro, accessible, rapide à itérer | Fluent UI React |
| Moteur IA | **Sidecar Python** (processus séparé, communication locale) | Écosystème ML mature, remplaçable brique par brique | Tout en Rust + ONNX (plus tard, si besoin) |
| ASR | **faster-whisper** (CTranslate2), modèles tiny → large-v3-turbo | Bon rapport vitesse/qualité, CPU int8 et CUDA | whisper.cpp |
| VAD | **Silero VAD** | Léger, fiable, découpe les phrases | WebRTC VAD |
| Traduction | **CTranslate2** avec NLLB-200 (distillé) ou Opus-MT selon la paire | Hors ligne, rapide, nombreuses langues | MADLAD, LLM local |
| TTS | **Piper** (rapide, CPU) en défaut ; **Kokoro** en option qualité | Latence faible, voix hors ligne | XTTS (trop lent pour le direct sur CPU) |
| Capture | **chrome.tabCapture + offscreen document** | Audio d’un onglet précis, sans pilote | WASAPI loopback (mode secours) |
| Liaison ext ↔ app | **Native Messaging** (découverte, lancement, handshake) + **WebSocket local avec jeton** (flux audio) | Native Messaging est limité en taille de message, inadapté au flux continu | – |
| Audio sortie | Lecture via **WASAPI** (périphérique choisi), volume par application via l’API Core Audio | Contrôle réel de ce qui sort | – |

L’agent doit **valider ces choix par des spikes** (section 6) avant de s’y engager. Si une mesure les contredit, il propose une alternative argumentée au lieu de forcer.

## 4. Pipeline de doublage

1. **Capture** : trames de 20 à 30 ms, ré-échantillonnées en 16 kHz mono (côté offscreen).
2. **VAD** : détecte début/fin de parole, évite de transcrire le silence et la musique pure.
3. **ASR en flux** : fenêtre glissante avec stabilisation du texte (ne confirmer un mot que lorsqu’il est stable sur plusieurs passes, principe « local agreement »). On n’envoie à la traduction que du texte **stabilisé**.
4. **Segmentation** : découpe en phrases ou groupes de sens (ponctuation, pauses). La traduction travaille par segment, avec 1 à 2 segments de contexte précédent.
5. **Traduction** : par segment, glossaire utilisateur optionnel (noms propres, termes).
6. **TTS** : synthèse par segment, mise en file.
7. **Calage temporel** : si la voix doublée est plus longue que l’original, accélération légère (limite à \~1,25×), puis reformulation plus courte si disponible, puis accumulation de retard.
8. **Lecture + mixage** : ducking de l’original (réglable de 0 à 100 %), volume du doublage, limiteur anti-saturation.

**Gestion du retard** (important) : si le retard dépasse un seuil configurable, l’extension peut **mettre la vidéo en pause** brièvement ou proposer un mode « décalage fixe » (la vidéo est retardée de N secondes pour que le doublage tombe en phase). À prévoir dans le protocole dès le départ, même si implémenté plus tard.

## 5. Contrôle audio

- Choix du **périphérique de sortie** pour le doublage et pour l’original.
- **Ducking automatique** : l’original baisse quand le doublage parle, remonte entre les phrases (attaque/relâchement réglables).
- **Mixeur** : curseurs Original / Doublage / Maître, bouton muet, raccourcis globaux.
- **Prévention de boucle** : en mode capture d’onglet, le doublage joué par l’app ne repasse pas dans l’onglet. En mode loopback système, utiliser la capture par processus avec **exclusion du processus de l’app** ; sinon refuser de démarrer et afficher une explication claire.
- **Diagnostic** : indicateurs de niveau en temps réel, détection d’écrêtage, test de latence.

## 6. Plan de démarrage (ordre imposé : risques d’abord)

L’agent ne commence **pas** par l’interface. Il commence par prouver que les points risqués fonctionnent.

**Spike A – Capture d’onglet → app → retour audio.** Extension minimale (tabCapture + offscreen) qui envoie le PCM par WebSocket à un petit serveur local qui le renvoie ; mesurer la latence aller-retour et la stabilité. *Critère* : flux continu sur 10 min sans coupure, latence réseau locale < 50 ms.

**Spike B – ASR en flux.** Script Python qui reçoit le flux, applique VAD + faster-whisper, et affiche le texte stabilisé avec horodatage. Banc d’essai sur 3 vidéos réelles (parole claire, parole rapide, musique de fond). *Critère* : délai de stabilisation médian mesuré et consigné par modèle (tiny, small, large-v3-turbo) en CPU et GPU.

**Spike C – Traduction + TTS.** Chaîne texte → traduction → voix, mesurer latence par phrase et qualité subjective pour 2 paires de langues. *Critère* : budget latence par étage documenté.

**Spike D – Audio Windows.** Lecture sur un périphérique choisi, ducking, volume par application, capture loopback avec exclusion de processus. *Critère* : aucune boucle de rétroaction démontrable.

À l’issue des spikes, l’agent produit un **rapport de décisions** (1 page) : ce qui est validé, ce qui change, budget de latence réel. Seulement ensuite commence le développement.

**Jalons suivants**

- **M1 – Tranche verticale** : une paire de langues, un modèle par étage, doublage fonctionnel sur YouTube, interface minimale.
- **M2 – Gestionnaire de modèles** : catalogue JSON signé, téléchargement avec reprise et somme de contrôle, détection matériel, recommandations automatiques (« Rapide / Équilibré / Qualité »).
- **M3 – Contrôle audio complet** : mixeur, ducking, périphériques, raccourcis globaux.
- **M4 – Confort** : sous-titres traduits superposés, glossaire, profils par site, historique de session.
- **M5 – Finition** : installateur, mise à jour automatique, journalisation, télémétrie désactivée par défaut, Firefox.

## 7. Structure du dépôt (monorepo)

```
/apps
  /desktop          Tauri 2 (src-tauri en Rust, UI React/TS)
  /extension        MV3 : service-worker, offscreen, content, popup
/engine             Sidecar Python : vad/ asr/ mt/ tts/ pipeline/ server/
/packages
  /protocol         Schémas des messages (source unique, types TS + Python générés)
  /ui-kit           Composants et design tokens partagés app/extension
/catalog            models.json (id, langues, taille, hash, licence, perf attendue)
/docs               ADR (décisions), rapports de spikes, benchmarks
/scripts            Outils de banc d'essai et de build
```

**Règle** : le contrat entre extension, app et moteur vit dans `/packages/protocol`. Toute modification passe par là, versionnée, avec rétrocompatibilité.

## 8. Protocole (extrait)

- Handshake : version du protocole, jeton d’appairage généré par l’app, origine de l’extension vérifiée.
- Flux binaire : trames PCM 16 bits, 16 kHz, mono, avec numéro de séquence et horodatage.
- Messages de contrôle JSON : `session.start`, `session.stop`, `config.update`, `status`, `transcript.partial`, `transcript.final`, `translation.final`, `dub.segment`, `error`, `metrics`.
- Le WebSocket écoute **uniquement 127.0.0.1**, jeton obligatoire, port dynamique communiqué par Native Messaging.

## 9. Frontend : direction de design

**Esprit** : outil de précision, calme, lisible. Pas de gadgets. Inspiré des applications Windows 11 récentes.

- **Fond** : thème sombre par défaut + thème clair, effet Mica/acrylique léger sur la fenêtre (via window-vibrancy).
- **Typographie** : Inter (ou Segoe UI Variable), échelle sobre, chiffres tabulaires pour les compteurs et latences.
- **Couleurs** : palette neutre, **un seul accent** (bleu profond), états sémantiques discrets (vert prêt, ambre dégradé, rouge erreur). Tout en variables CSS (design tokens) partagées avec l’extension.
- **Composants** : shadcn/ui + Radix (accessibilité, clavier, focus visibles), icônes lucide, coins arrondis modérés (8 px), espacements sur grille de 4 px, animations courtes (≤ 150 ms) et désactivables.

**Écrans**

1. **Session en direct** : état du pipeline (capture → transcription → traduction → voix) avec voyants, indicateur de latence, transcription originale et traduite défilant côte à côte, mixeur audio compact, bouton Démarrer/Arrêter bien visible.
2. **Modèles** : catalogue en cartes ou tableau (langues, taille, vitesse, qualité, licence), téléchargement avec progression, recommandation selon le matériel.
3. **Audio** : périphériques, ducking, niveaux en temps réel, test.
4. **Langues et voix** : paires de langues, voix par langue, écoute d’un échantillon, glossaire.
5. **Paramètres et diagnostic** : raccourcis, démarrage avec Windows, journaux, export de rapport de bug.

**Popup d’extension** : interrupteur principal, langue cible, deux curseurs (original / doublage), état de connexion à l’app. Rien d’autre.

**États à concevoir dès le départ** : app non lancée, app lancée mais aucun modèle installé, téléchargement en cours, GPU absent, retard excessif, erreur de capture, mode secours actif.

## 10. Qualité, tests et performances

- **Budget de latence** par étage consigné et vérifié automatiquement (banc d’essai rejouant des fichiers audio de référence).
- **Corpus de test** : 10 extraits (langues, accents, vitesses, musique de fond) avec transcription de référence ; suivi du WER et d’un score de qualité de traduction.
- Tests unitaires du moteur et du protocole ; tests d’intégration extension ↔ app ; test de stabilité de 60 min.
- Surveillance de l’utilisation CPU/GPU/RAM, seuils d’alerte dans l’UI.
- Journalisation locale structurée, aucune donnée audio conservée par défaut.

## 11. Risques connus à traiter explicitement

- **Latence perçue** : un doublage « en direct » aura toujours un retard ; c’est pourquoi le calage temporel et le décalage de la vidéo sont prévus.
- **Contenus protégés / conditions des sites** : vérifier le comportement de la capture d’onglet sur les lecteurs protégés et rester dans un usage personnel ; documenter les limites plutôt que les contourner.
- **Taille et licences des modèles** : chaque modèle du catalogue porte sa licence ; l’UI l’affiche avant téléchargement.
- **Manifest V3** : le service worker s’endort ; l’état durable vit dans l’offscreen document et dans l’app.
- **Packaging du sidecar Python** : prévoir tôt (PyInstaller ou environnement embarqué) car cela impacte la taille et le démarrage.

## 12. Protocole de travail de l’agent

1. Relire ce document, lister les questions ouvertes, **ne pas deviner** : poser les questions bloquantes à l’utilisateur, avancer sur le reste.
2. Exécuter les spikes A à D dans l’ordre, produire le rapport de décisions.
3. Travailler par **petites tranches verticales testables**, une branche et un ADR par décision structurante.
4. Mesurer avant d’optimiser. Toute affirmation de performance est accompagnée d’un chiffre et de la machine utilisée.
5. Après chaque jalon : démonstration reproductible (script ou vidéo), mise à jour de `/docs`, liste des écarts avec ce document.
6. En cas de blocage de plus d’une heure sur un point : documenter les options, recommander, demander validation.

## 13. Rôle de Claude (architecte et relecteur) et façon de raisonner

Claude ne se contente pas de fournir un plan ; il reste l’interlocuteur d’architecture et de revue tout au long du projet.

**Ce que Claude fera**

- Concevoir et maintenir l’architecture, le protocole et les ADR ; trancher entre alternatives avec des critères explicites.
- Relire chaque rapport de spike et chaque jalon, repérer les écarts, les risques et les angles morts.
- Réviser le code critique (capture, pipeline temps réel, audio, sécurité du WebSocket) et proposer des correctifs précis.
- Concevoir l’interface : maquettes, tokens, composants, états vides et erreurs, accessibilité.
- Écrire ou affiner les prompts, scripts de banc d’essai et plans de test.

**Comment Claude raisonne pour viser l’excellence**

1. **Les risques d’abord** : on prouve ce qui peut tout faire échouer (capture, latence, boucle audio) avant d’investir dans le reste.
2. **Mesurer plutôt que croire** : aucune décision de modèle ou de performance sans benchmark sur des données réalistes.
3. **Tranches verticales** : un petit doublage complet et fonctionnel vaut mieux que cinq briques parfaites mais déconnectées.
4. **Interfaces stables, implémentations remplaçables** : chaque étage (ASR, traduction, TTS) est interchangeable derrière un contrat clair.
5. **Dégrader avec élégance** : chaque panne (pas de GPU, modèle absent, retard) a un comportement prévu et un message clair.
6. **Simplicité visible** : l’utilisateur voit peu de réglages, bien choisis ; la complexité reste dans les modes avancés.
7. **Honnêteté technique** : si une exigence est irréaliste (ex. synchronisation parfaite en direct), Claude le dit et propose la meilleure approximation.

## 14. Questions ouvertes pour l’utilisateur

- Langues source et cible prioritaires ?
- Configuration matérielle : GPU (marque, VRAM), RAM, version de Windows ?
- Navigateur principal : Chrome, Edge ou Firefox ?
- Voix : neutre/naturelle suffisante, ou souhait de conserver le timbre du locuteur plus tard ?
- Usage : vidéos préenregistrées, directs, ou les deux ?
