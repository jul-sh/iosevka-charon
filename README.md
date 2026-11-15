# Iosevka Charon

Iosevka Charon is a quasi-proportional font excellent for technical writing and dense UI. Iosevka Charon Mono is a true monospace font tuned for coding and terminal use. These font families are unique derivatives of [Iosevka](https://github.com/be5invis/Iosevka) (an open source font project) by [be5invis](https://github.com/be5invis); built in a manner that makes them Google Fonts compliant.

![Iosevka Charon specimen](documentation/iosevka-charon.png)

![Iosevka Charon Mono specimen](documentation/iosevka-charon-mono.png)

## Iosevka Caleuche

Iosevka Caleuche is Iosevka Charon re-proportioned to pair with [Kerberos](https://github.com/jul-sh/Kerberos), a Dutch-baroque text serif. It uses Kerberos 1.4.2's vertical metrics: ascenders at 741 and descenders at −233 per 1000 em, the same default line height (1.205) and the same underline. It comes in Light, Regular, Medium and Bold, and its italics lean 14.3° to match Kerberos's italic. Caleuche keeps Charon's letterform choices and its existing width setting.

Iosevka Caleuche also comes as variable fonts that follow Kerberos's current x-height at every size, one for each weight and style in `fonts/iosevkacaleuche/variable/`. They carry optical size (`opsz`, 6–72, default 12) and lowercase height (`YTLC`, 450–550, default 500). Their targets are measured from the actual Kerberos outlines at grade 0, including all optical-size breakpoints and the lower, normal and taller lowercase settings.

| Regular roman x-height (per 1000 em) | 8 pt | 12 pt | 14 pt | 18 pt | 36 pt and up |
| --- | --- | --- | --- | --- | --- |
| `YTLC` 450 | 438 | 415 | 415 | 407 | 402 |
| `YTLC` 500 (default) | 487 | 460 | 461 | 451 | 447 |
| `YTLC` 550 | 536 | 506 | 506 | 497 | 491 |

The static drawings keep their original proportions. Use the variable fonts for both families with the same `opsz` and `YTLC` values to match their lowercase heights; heights are rounded to whole font units. For explicit optical sizing in CSS, convert nominal pixels to points (`opsz = font-size × 0.75`). Apply the same visual size adjustment to both faces when scaling the pair.

Regular is drawn at shape weight 450 and labeled 400 to pair with Kerberos Regular. The build plan keeps the drawing and width independent of its menu/CSS weight.

The static drawing zones remain pinned from Kerberos 1.4.2. Variable targets and source font hashes are refreshed separately in [`sources/caleuche-kerberos.json`](sources/caleuche-kerberos.json), currently from Kerberos font version 1.413. Regular matches Kerberos's public weight 400 even though Caleuche's approved Regular drawing uses shape weight 450.

Iosevka builds at another x-height do not interpolate with these, so [`scripts/caleuche_variable.py`](scripts/caleuche_variable.py) derives both shorter and taller lowercase from each static: the x-height zone changes while capitals, ascenders, descenders and every advance width stay, accents and dots ride along, and mark positioning follows. The variable fonts are unhinted, like Kerberos's.

`make postprocess` automatically refreshes the variable targets when newer fonts exist in the sibling `../Kerberos` checkout. Set `KERBEROS_DIR` to use another checkout, or refresh explicitly:

```sh
make sync-caleuche-metrics KERBEROS_DIR=/path/to/Kerberos
```

The exporter also accepts exact TTF or WOFF2 inputs and a separate output path:

```sh
python3 scripts/sync_caleuche_kerberos.py \
  --roman /path/to/roman.ttf --italic /path/to/italic.ttf \
  --output /path/to/metrics.json
```

The exporter preserves the drawn static metrics, discovers optical breakpoints from `avar` and `gvar`, and measures all eight weight/style pairings at YTLC 450, 500 and 550. Unchanged inputs leave the snapshot timestamp unchanged. Without local Kerberos fonts, CI and standalone builds use the committed snapshot and do not access the network.

Download Caleuche from [`iosevka-caleuche.zip`](https://github.com/jul-sh/iosevka-charon/releases), separate from the Charon downloads. It contains static TrueType fonts in `fonts/iosevkacaleuche/`, matching `opsz`/`YTLC` variable TrueType fonts in `fonts/iosevkacaleuche/variable/`, and WOFF2 webfonts in `webfonts/{full,latin-ext,latin}/iosevkacaleuche/` (with variable webfonts in each subset's `variable/` directory). The `iosevka-charon.zip` and `iosevka-charon-webfonts.zip` downloads contain only Charon and Charon Mono.

The name comes from Caleuche Chasma, a canyon on Pluto's moon Charon named after the ghost ship of Chiloé.

![Iosevka Caleuche specimen](documentation/iosevka-caleuche.png)

241 Supported Languages:

Abkhazian, Afar, Afrikaans, Aghem, Akan, Akoose, Albanian, Anii, Aragonese, Armenian, Asturian, Asu, Atsam, Azerbaijani, Bafia, Baluchi (bal_latn), Bambara, Basaa, Bashkir, Basque, Belarusian, Bemba, Bena, Betawi, Bosnian, Breton, Bulgarian, Caddo, Catalan, Cebuano, Central Atlas Tamazight, Chechen, Chickasaw, Chiga, Chinese (zh_latn), Choctaw, Church Slavic, Chuvash, Colognian, Cornish, Corsican, Croatian, Czech, Danish, Duala, Dutch, Embu, English, Erzya, Esperanto, Estonian, Ewe, Ewondo, Faroese, Filipino, Finnish, French, Friulian, Fula, Ga, Galician, Ganda, German, Greek, Guarani, Gusii, Haitian Creole, Hausa, Hawaiian, Hindi (Latin), Hungarian, Icelandic, Ido, Igbo, Inari Sami, Indonesian, Interlingua, Interlingue, Inuktitut (iu_latn), Irish, Italian, Javanese, Jju, Jola-Fonyi, Kabuverdianu, Kabyle, Kaingang, Kako, Kalaallisut, Kalenjin, Kamba, Kara-Kalpak, Kazakh, Kenyang, Kikuyu, Kinyarwanda, Konkani (kok_latn), Koyra Chiini, Koyraboro Senni, Kpelle, Kurdish, Kuvi, Kwasio, Kyrgyz, Kʼicheʼ, Lakota, Langi, Latgalian, Latin, Latvian, Ligurian, Lingala, Lithuanian, Lojban, Lombard, Low German, Lower Sorbian, Luba-Katanga, Lule Sami, Luo, Luxembourgish, Luyia, Macedonian, Machame, Makhuwa, Makhuwa-Meetto, Makonde, Malagasy, Malay, Maltese, Manx, Mapuche, Masai, Meru, Metaʼ, Mi'kmaw, Mohawk, Moksha, Mongolian, Morisyen, Mundang, Muscogee, Māori, Nama, Navajo, Ngiemboon, Ngomba, Nheengatu, Nigerian Pidgin, North Ndebele, Northern Frisian, Northern Sami, Northern Sotho, Norwegian, Norwegian Bokmål, Norwegian Nynorsk, Nuer, Nyanja, Nyankole, Obolo, Occitan, Oromo, Ossetic, Papiamento, Pijin, Polish, Portuguese, Prussian, Quechua, Riffian, Romanian, Romansh, Rombo, Rundi, Russian, Rwa, Saho, Samburu, Sango, Sangu, Sardinian, Scottish Gaelic, Sena, Serbian, Shambala, Shona, Sicilian, Sidamo, Silesian, Skolt Sami, Slovak, Slovenian, Soga, Somali, South Ndebele, Southern Sami, Southern Sotho, Spanish, Sundanese, Swahili, Swati, Swedish, Swiss German, Tachelhit (shi_latn), Taita, Tajik, Taroko, Tasawaq, Tatar, Teso, Tok Pisin, Toki Pona, Tongan, Tsonga, Tswana, Turkish, Turkmen, Tuvinian, Tyap, Ukrainian, Upper Sorbian, Uzbek, Vai (vai_latn), Venda, Venetian, Vietnamese, Volapük, Vunjo, Walloon, Walser, Warlpiri, Welsh, Western Frisian, Wolof, Xhosa, Yakut, Yangben, Yoruba, Zarma, Zhuang, Zulu

## Building and testing

Clone via `git clone --depth 10 --branch main https://github.com/jul-sh/iosevka-charon.git` to avoid downloading the entire upstream history.

The Make targets rely on the Nix flake dev shell, which not only bootstraps the Python venv but also supplies the native toolchain required to build the fonts (e.g., Node, ttfautohint, and Git). If Nix is installed, `make` automatically enters the flake dev shell; when Nix is absent but Docker is available, the same flow runs inside the official `nixos/nix` container. With either tool installed, you can rely solely on the standard GNU Make entry points:

- `make build` – enter the Nix shell, build the fonts.
- `make test` – validate built fonts for Google Font compliance.
- see the Makefile for more details.

## Tooling

- Nix flake in `flake.nix` (root) provisions Node, Python with all font processing packages, native build tools (like ttfautohint), and other supporting dependencies.
- `sources/iosevka` is a git subtree containing the upstream Iosevka sources and Iosveka Charon build plan.
- `scripts/` contains scripts for building, and post processing to achieve Google Fonts compliance.

## Repository layout

- `sources/` – Iosevka subtree, build plans → `unprocessed_fonts/`
- `scripts/` – build script and google fronts post-processing script that transform `unprocessed_fonts/` → `fonts/`
- `fonts/` – Google Fonts TTFs created by `make build` (gitignored)
- `out/` – QA reports and proofs from `make test` / `make proof` (gitignored)
- `documentation/` – specimen assets (from the Google Fonts template)
- `flake.nix` – Nix development environment configuration

## License

Code, build tooling, and documentation are licensed under the MIT License (see
`LICENSE`). The font files remain under the SIL Open Font License 1.1 (see
`OFL.txt`).
