# Scripts & CI Matérielle (KiBot + Stock JLCPCB / LCSC)

Ce dossier regroupe les outils d'automatisation utilisés en local et dans la CI GitHub Actions ([.github/workflows/kibot.yml](../.github/workflows/kibot.yml)) avec [KiBot](../.kibot/kibot.yaml).

---

## 1. Vérifier le stock BOM en local (`check_lcsc_stock.py`)

Le script `check_lcsc_stock.py` fonctionne **sans aucune dépendance externe** (Python 3.8+ standard). Il découvre automatiquement tous les fichiers `*.kicad_sch` à la racine du projet, lit les champs `LCSC`, `MPN`, `Manufacturer` et `DNP`, puis interroge en direct l'API publique **JLCPCB** (`cart.jlcpcb.com`) avec fallback **LCSC** (`wmsc.lcsc.com`).

```bash
# Vérification standard (alerte sous 500 pièces)
python scripts/check_lcsc_stock.py

# Seuil personnalisé + sauvegarde du rapport Markdown
python scripts/check_lcsc_stock.py --low-threshold 1000 --summary-file build/stock.md

# Mode strict (code retour != 0 si un composant monté est à 0 en stock)
python scripts/check_lcsc_stock.py --fail-on-oos

# Depuis un export BOM CSV au lieu des .kicad_sch
python scripts/check_lcsc_stock.py --bom-csv build/BOM/BR-Motor-bom.csv
```

### Légende des statuts
- ✅ **En stock** : quantité `>= low-threshold`
- ⚠️ **Stock faible** : `1 <= stock < low-threshold` *(émet un `::warning::` dans GitHub Actions)*
- 🔴 **RUPTURE (0)** : stock nul *(émet un `::warning::`, ou bloque si `--fail-on-oos`)*
- ⚪ **DNP** : composant *Do Not Populate* (informatif, ne déclenche pas d'alerte)
- ℹ️ **Sans code LCSC** : composant sourcé hors LCSC (ex. Mouser/DigiKey)

---

## 2. Fonctionnement de la CI GitHub Actions (`KiBot` + `Stock`)

Le workflow [.github/workflows/kibot.yml](../.github/workflows/kibot.yml) tourne sur chaque `push`, `PR`, manuellement (*Run workflow*), et **chaque lundi à 8h UTC** :

| Job | Image / Outil | Actions réalisées |
| :--- | :--- | :--- |
| **`kibot-ci`** | `ghcr.io/inti-cmnb/kicad10_auto_full:latest` | **ERC** bloquant · **DRC** (résumé Markdown) · **PDF schéma** · **iBoM** · **BOM CSV/HTML** · **Pack JLCPCB** (Gerbers + Drill `.zip`, BOM LCSC, CPL avec rotations `_rot_footprint_jlcpcb`) · **STEP & rendus 3D** |
| **`bom-stock`** | Python 3.11 | Exécute `scripts/check_lcsc_stock.py`, publie le tableau de stock dans le *Job Summary* GitHub et l'uploade en artifact |

### Passer le DRC en mode strict (une fois le routage PCB terminé)
Dans [.github/workflows/kibot.yml](../.github/workflows/kibot.yml), modifie simplement :
```yaml
env:
  STRICT_DRC: 'true'
```
*(Tu peux aussi activer `strict_drc` ou `fail_on_oos` ponctuellement depuis le bouton **Run workflow** sur GitHub.)*

---

## 3. Réutiliser cette CI sur un autre projet KiCad 10

Le script et la config KiBot sont **100 % génériques** (aucun nom de feuille en dur) :

1. Copie ces 3 dossiers à la racine du nouveau dépôt KiCad :
   - `.kibot/kibot.yaml`
   - `.github/workflows/kibot.yml`
   - `scripts/check_lcsc_stock.py`
2. Dans `.github/workflows/kibot.yml`, change uniquement :
   ```yaml
   env:
     PROJECT_NAME: NomDeTonProjet   # correspond à <NomDeTonProjet>.kicad_sch / .kicad_pcb
   ```
3. Assure-toi que tes composants ont bien une propriété **`LCSC`** (`Cxxxxx`) dans tes schémas, ajoute `build/` à ton `.gitignore`, puis `git push` !
