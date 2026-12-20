# App de doublage

Prototype d'une application de doublage local anglais ↔ français, destinée à Windows 11 et aux navigateurs Chrome et Edge.

## État du projet

- `apps/desktop` : application Tauri et interface React/TypeScript de prévisualisation ; navigation, préférences de langue, voix et mixage enregistrées localement. **L'interface n'est pas reliée à l'audio ou à un moteur IA.** Les contrôles audio ne modifient pas encore le son.
- `engine` : premier banc d’essai de transcription sur fichier WAV avec modèle local, sans streaming. Voir [le spike B](docs/spikes/02-asr-fichier.md).
- `apps/extension/spike-a` et `scripts/spike-a` : prototype expérimental de capture d'onglet et écho local pour Edge en priorité. Voir [le guide Edge](docs/extension-edge.md). Voir [les instructions du spike A](docs/spikes/01-capture-echo.md).
- `docs/architecture-reference.md` : architecture et objectifs fournis pour le projet.

L'interface est développée avant validation des spikes à la demande de l'utilisateur ; aucun objectif de latence n'a été validé. Ce prototype ne produit pas encore de doublage ni d'exécutable Windows.

## Développement de l'interface

```sh
cd apps/desktop
npm ci
npm run dev
```

## GitHub Actions

Le workflow `Windows — préversion et tests` exécute les tests et construit un installateur Windows de prévisualisation, non signé, si la compilation réussit. L'artefact `voix-preview-windows-unsigned` ne contient pas de moteur de doublage fonctionnel. Voir [préversion Windows](docs/preversion-windows.md). Les essais réels de capture sous Windows, Chrome et Edge restent à effectuer.
