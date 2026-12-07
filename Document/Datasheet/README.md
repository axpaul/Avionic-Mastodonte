# Datasheets — Avionic-Mastodonte (BR-Motor)

Index des fiches techniques des composants actifs, discrets, protections et connecteurs utilisés sur **BR-Motor (Avionic-Mastodonte)**.

| Réf. schéma | Composant | Rôle | Boîtier | Datasheet locale |
| :--- | :--- | :--- | :--- | :--- |
| `U1` | `LM340AT-5.0/NOPB` | Régulateur linéaire 5 V / 1,5 A *(sourcé hors LCSC)* | TO-220-3 | [LM340.pdf](LM340.pdf) |
| `U2`, `U3`, `U4` | `DRV8872DDAR` | Driver moteur pont en H 45 V / 3,6 A (`nFAULT`) | HTSOP-8-EP | [DRV8872.pdf](DRV8872.pdf) |
| `U5`, `U6` | `TLP292(TPL,E` *(ACPL-214)* | Optocoupleur entrée AC/DC 80 V / 3750 Vrms | SOP-4 | [TLP292.pdf](TLP292.pdf) |
| `U7` | `74HC14` | Hex inverseur à trigger de Schmitt (2–6 V) | SOIC-14 | [SN74HC14.pdf](SN74HC14.pdf) |
| `U8` | `ADUM1281ARZ-RL7` | Isolateur numérique bidirectionnel double voie 3 kVrms | SOIC-8 | [ADuM1281.pdf](ADuM1281.pdf) |
| `Q1` | `SQD50P04-13L_GE3` | MOSFET canal P 40 V / 50 A (protection inversion polarité) | TO-252AA (DPAK) | [SQD50P04-13L.pdf](SQD50P04-13L.pdf) |
| `Q2` | `BSS138` | MOSFET canal N 50 V / 340 mA (commande buzzer) | SOT-23 | [BSS138.pdf](BSS138.pdf) |
| `D1` | `1N4148WT` | Diode de commutation rapide 100 V / 150 mA (roue libre buzzer) | SOD-523 | [1N4148WT.pdf](1N4148WT.pdf) |
| `D4` | `SMAJ14A` | Diode TVS unidirectionnelle 14 V / 400 W (protection `VCC_BAT`) | SMA (DO-214AC) | [SMAJ14A.pdf](SMAJ14A.pdf) |
| `F1` | `1812L260/16MR` | Fusible réarmable PPTC 16 V / 2,6 A | 1812 | [1812L260_16MR.pdf](1812L260_16MR.pdf) |
| `BZ1` | `TMB12A05` | Buzzer électromagnétique actif 5 V / 2,4 kHz / 85 dB | Ø12×9,5 mm RM7,6 TH | [TMB12A05.pdf](TMB12A05.pdf) |
| `J1` | `22850120ANG1SYA01` | Connecteur femelle 20 broches pas 2,54 mm (RP2040-YD / Pico) | TH 2,54 mm | [JILN_22850120ANG1SYA01.pdf](JILN_22850120ANG1SYA01.pdf) |
| `J2`–`J14` | `B2B/B3B/B4B/B6B-XH-A(LF)(SN)` | Connecteurs JST XH pas 2,50 mm verticaux traversants | JST XH | [JST_XH_eXH.pdf](JST_XH_eXH.pdf) |
