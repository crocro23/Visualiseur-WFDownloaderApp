# Visualiseur-WFDownloaderApp

[![Python](https://img.shields.io/badge/Python-3.x-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![HTML](https://img.shields.io/badge/Interface-HTML-E34F26?logo=html5&logoColor=white)](Galerie.html)
[![Windows](https://img.shields.io/badge/Plateforme-Windows-0078D4?logo=windows&logoColor=white)](https://www.microsoft.com/windows)

Une galerie locale pour parcourir les images, vidéos et Reels téléchargés depuis Instagram avec **WFDownloaderApp**. Elle présente les publications dans une interface web légère, permet de supprimer des fichiers vers la Corbeille Windows et peut générer des transcriptions locales des vidéos.

## Fonctionnalités

- Affichage des publications par compte source
- Lecture des images et des vidéos, avec support des miniatures de couverture
- Suppression d'une publication vers la Corbeille Windows
- Extraction automatique du son des vidéos
- Transcription locale avec Whisper et `whisper-cli.exe`
- Serveur HTTP local sans exposition vers Internet
- Interface consultable dans le navigateur par défaut
- Mise en cache temporaire des transcriptions dans `Transcriptions/`

## Structure du projet

```text
Visualiseur-WFDownloaderApp/
├── Galerie.py              # Serveur HTTP et logique de transcription
├── Galerie.html            # Interface de la galerie
├── Ouvrir la galerie.cmd   # Lanceur Windows
├── config.jpg              # Illustration de configuration
├── github.cmd              # Script d'initialisation Git
└── README.md
```

## Prérequis

- Windows
- Python 3
- `ffmpeg` disponible dans le `PATH`
- Whisper.cpp avec `whisper-cli.exe`
- Un modèle Whisper au format GGML, par exemple `ggml-base.bin`

## Installation

1. Clonez le dépôt :

   ```cmd
   git clone https://github.com/crocro23/Visualiseur-WFDownloaderApp.git
   cd Visualiseur-WFDownloaderApp
   ```

2. Vérifiez que Python est installé :

   ```cmd
   python --version
   ```

3. Installez FFmpeg et ajoutez son dossier à la variable d'environnement `PATH`.

4. Installez ou compilez Whisper.cpp et placez les fichiers attendus par `Galerie.py` :

   ```text
   ..\work\whisper\Release\whisper-cli.exe
   ..\work\ggml-base.bin
   ```

   Les chemins sont relatifs à la racine du dépôt. Par exemple, si le dépôt se trouve dans `C:\Projets\Visualiseur-WFDownloaderApp`, les fichiers peuvent être placés dans `C:\Projets\work\whisper\Release\whisper-cli.exe` et `C:\Projets\work\ggml-base.bin`.

## Configuration

Dans `Galerie.py`, adaptez la liste `FOLDERS` aux dossiers contenant les téléchargements WFDownloaderApp :

```python
FOLDERS = [
    Path(r"D:\Temp\compte1\reels"),
    Path(r"D:\Temp\compte2\reels"),
]
```

Chaque dossier doit contenir les fichiers médias et, idéalement, les métadonnées JSON du même téléchargement.

Les transcriptions sont enregistrées sous `Transcriptions/`. Les dossiers peuvent être ajustés avec `TRANSCRIPT_FOLDERS` dans `Galerie.py`.

## Utilisation

Double-cliquez sur **`Ouvrir la galerie.cmd`**, ou lancez :

```cmd
python Galerie.py
```

Une adresse locale comme `http://127.0.0.1:<port>/` s'ouvre automatiquement dans le navigateur.

### Convention des fichiers

Le programme reconnaît les images `.jpg`, `.jpeg`, `.png`, `.webp` et les vidéos `.mp4`. Il regroupe les médias dont le nom commence par un identifiant Instagram de 11 caractères.

Exemples :

```text
ABC12345678.mp4
ABC12345678_cover.jpg
ABC12345678_1.jpg
ABC12345678.json
```

## Sécurité et confidentialité

- Le serveur écoute uniquement sur `127.0.0.1` : il n'est pas accessible depuis le réseau local.
- Les opérations de suppression exigent un jeton local généré au démarrage.
- Les publications supprimées depuis l'interface sont déplacées vers la **Corbeille de Windows**, pas définitivement effacées.
- Les transcriptions sont réalisées localement ; aucun service cloud n'est utilisé.

## Dépannage

### « Le moteur de transcription local est indisponible »

Vérifiez que :

- `ffmpeg.exe` est accessible depuis le terminal ;
- `whisper-cli.exe` existe à l'emplacement configuré ;
- le modèle `.bin` existe à l'emplacement configuré.

### Les fichiers n'apparaissent pas

- Vérifiez les chemins de `FOLDERS` dans `Galerie.py`.
- Vérifiez que les fichiers sont directement dans les dossiers configurés.
- Vérifiez les extensions prises en charge.
- Fermez et relancez la galerie pour reconstruire le catalogue.

## Licence

Aucune licence n'est actuellement définie pour ce dépôt. Aucun droit d'utilisation, de modification ou de redistribution n'est donc accordé par défaut hors des droits applicables.

## Auteur

[crocro23](https://github.com/crocro23)
