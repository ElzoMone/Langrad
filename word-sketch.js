/* Langrad Word Sketch — Step 1: stroke-by-stroke Paint-style SVG doodles.
 * Presentation layer only: observes #detail and adds an animated line sketch
 * for concrete words and spatial prepositions without touching saved data.
 */
(() => {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";
  const ARTICLES_RE = /^(?:der|die|das|ein|eine|einen|einem|einer|eines|den|dem|des)\s+/i;

  /* Hand-drawn starter pack (viewBox 0 0 120 100), strokes ordered naturally
   * as someone draws them in Paint: outline/base -> details.
   */
  const SKETCHES = {
    haus: {
      label: "das Haus",
      kind: "object",
      strokes: [
        "M 28 86 L 27 49 L 92 48 L 93 86 Z",
        "M 21 51 L 60 17 L 99 50",
        "M 76 30 L 76 19 L 85 19 L 85 38",
        "M 52 86 L 52 64 L 68 64 L 68 86",
        "M 64 75 L 65 75",
        "M 34 59 L 46 59 L 46 71 L 34 71 Z",
        "M 40 59 L 40 71",
        "M 34 65 L 46 65",
        "M 74 59 L 86 59 L 86 71 L 74 71 Z",
        "M 80 59 L 80 71"
      ]
    },
    katze: {
      label: "die Katze",
      kind: "object",
      strokes: [
        "M 37 46 C 35 66 44 79 60 79 C 77 79 85 65 83 46 C 81 36 73 31 60 31 C 47 31 39 36 37 46",
        "M 39 39 L 33 17 L 51 31",
        "M 81 39 L 87 17 L 69 31",
        "M 50 51 C 50 49 52 49 52 51 C 52 53 50 53 50 51",
        "M 68 51 C 68 49 70 49 70 51 C 70 53 68 53 68 51",
        "M 57 59 L 63 59 L 60 63 Z",
        "M 60 63 C 58 68 53 69 51 66",
        "M 60 63 C 62 68 67 69 69 66",
        "M 43 58 L 24 55",
        "M 43 63 L 25 65",
        "M 77 58 L 96 55",
        "M 77 63 L 95 65",
        "M 81 74 C 95 75 103 65 98 54"
      ]
    },
    sonne: {
      label: "die Sonne",
      kind: "object",
      strokes: [
        "M 60 31 C 71 31 79 39 79 50 C 79 62 70 70 59 70 C 48 70 40 61 40 50 C 40 39 49 31 60 31",
        "M 60 22 L 60 11",
        "M 80 30 L 89 21",
        "M 88 50 L 99 50",
        "M 80 70 L 89 79",
        "M 60 78 L 60 89",
        "M 40 70 L 31 79",
        "M 32 50 L 21 50",
        "M 40 30 L 31 21"
      ]
    },
    baum: {
      label: "der Baum",
      kind: "object",
      strokes: [
        "M 54 88 C 56 74 56 64 55 51",
        "M 66 88 C 64 74 64 64 65 51",
        "M 44 88 L 76 88",
        "M 42 54 C 28 53 26 36 39 32 C 39 18 57 12 67 21 C 80 17 92 28 86 39 C 95 45 90 58 76 56 C 68 62 50 61 42 54",
        "M 56 54 L 47 45",
        "M 64 53 L 72 44"
      ]
    },
    buch: {
      label: "das Buch",
      kind: "object",
      strokes: [
        "M 60 30 L 60 78",
        "M 60 30 C 47 25 32 25 20 30 L 20 77 C 32 72 47 72 60 78",
        "M 60 30 C 73 25 88 25 100 30 L 100 77 C 88 72 73 72 60 78",
        "M 28 41 L 51 40",
        "M 28 50 L 51 49",
        "M 28 59 L 47 58",
        "M 69 40 L 92 41",
        "M 69 49 L 92 50",
        "M 69 58 L 86 59"
      ]
    },
    bruecke: {
      label: "die Brücke",
      kind: "object",
      strokes: [
        "M 14 55 C 40 44 80 44 106 55",
        "M 16 72 C 28 57 42 57 50 72",
        "M 50 72 C 58 57 72 57 82 72",
        "M 82 72 C 90 59 98 60 104 72",
        "M 26 42 L 26 51",
        "M 46 39 L 46 47",
        "M 74 39 L 74 47",
        "M 94 42 L 94 51",
        "M 16 44 C 42 35 78 35 104 44",
        "M 16 82 C 28 77 38 86 52 81 C 66 76 76 86 90 81 C 98 78 103 81 107 83"
      ]
    },
    berg: {
      label: "der Berg",
      kind: "object",
      strokes: [
        "M 14 82 L 48 26 L 76 82",
        "M 58 58 L 78 34 L 106 82",
        "M 12 82 L 108 82",
        "M 38 42 L 45 47 L 50 41 L 57 46",
        "M 71 43 L 77 46 L 84 43"
      ]
    },
    schiff: {
      label: "das Schiff",
      kind: "object",
      strokes: [
        "M 22 66 L 98 66 L 87 82 L 32 82 Z",
        "M 57 66 L 57 20",
        "M 57 23 L 89 58 L 57 58",
        "M 53 31 L 31 58 L 53 58",
        "M 15 88 C 28 83 39 92 52 87 C 66 82 77 92 91 87 C 99 84 104 87 108 88"
      ]
    },
    vogel: {
      label: "der Vogel",
      kind: "object",
      strokes: [
        "M 31 56 C 40 40 66 37 78 46 C 85 52 82 65 69 69 C 52 74 36 69 31 56",
        "M 78 47 L 94 49 L 79 55",
        "M 71 48 C 71 46 73 46 73 48 C 73 50 71 50 71 48",
        "M 33 59 L 17 53 L 22 64 L 34 62",
        "M 52 52 C 57 44 66 47 64 56 C 59 59 53 58 52 52",
        "M 53 71 L 51 84",
        "M 62 70 L 63 84"
      ]
    },
    brot: {
      label: "das Brot",
      kind: "object",
      strokes: [
        "M 21 67 C 21 43 37 33 60 33 C 83 33 99 43 99 67 C 99 75 91 77 60 77 C 29 77 21 75 21 67",
        "M 41 40 L 48 53",
        "M 56 37 L 63 51",
        "M 71 40 L 78 53"
      ]
    },
    hund: {
      label: "der Hund",
      kind: "object",
      strokes: [
        "M 36 53 C 36 39 46 31 60 31 C 74 31 84 39 84 53 C 84 68 74 77 60 77 C 46 77 36 68 36 53",
        "M 39 38 C 25 40 21 57 29 66 C 35 67 38 59 38 51",
        "M 81 38 C 95 40 99 57 91 66 C 85 67 82 59 82 51",
        "M 50 49 C 50 47 52 47 52 49 C 52 51 50 51 50 49",
        "M 68 49 C 68 47 70 47 70 49 C 70 51 68 51 68 49",
        "M 56 59 C 56 56 64 56 64 59 C 64 62 56 62 56 59",
        "M 60 62 L 60 68",
        "M 53 68 C 56 72 64 72 67 68"
      ]
    },
    wasser: {
      label: "das Wasser",
      kind: "object",
      strokes: [
        "M 18 37 C 28 29 38 45 48 37 C 58 29 68 45 78 37 C 88 29 96 42 103 37",
        "M 18 55 C 28 47 38 63 48 55 C 58 47 68 63 78 55 C 88 47 96 60 103 55",
        "M 18 73 C 28 65 38 81 48 73 C 58 65 68 81 78 73 C 88 65 96 78 103 73"
      ]
    },
    flugzeug: {
      label: "das Flugzeug",
      kind: "object",
      strokes: [
        "M 20 56 C 42 48 76 44 97 46 C 102 47 102 52 96 54 C 74 58 44 60 20 56",
        "M 53 49 L 40 24 L 54 25 L 67 47",
        "M 57 56 L 45 81 L 58 80 L 70 55",
        "M 26 53 L 19 37 L 28 38 L 35 52"
      ]
    },
    apfel: {
      label: "der Apfel",
      kind: "object",
      strokes: [
        "M 60 36 C 45 27 29 39 32 58 C 35 76 49 85 60 80 C 71 85 85 76 88 58 C 91 39 75 27 60 36",
        "M 60 35 C 60 26 63 20 67 16",
        "M 62 27 C 71 21 80 23 82 30 C 74 33 67 32 62 27"
      ]
    },
    tasse: {
      label: "die Tasse",
      kind: "object",
      strokes: [
        "M 31 44 L 34 78 C 35 83 44 85 56 85 C 68 85 76 83 78 78 L 81 44 Z",
        "M 80 51 C 94 50 96 71 79 71",
        "M 45 34 C 42 27 49 24 46 17",
        "M 58 34 C 55 27 62 24 59 17",
        "M 70 34 C 67 27 74 24 71 17"
      ]
    },
    brief: {
      label: "der Brief",
      kind: "object",
      strokes: [
        "M 19 30 L 101 30 L 101 76 L 19 76 Z",
        "M 19 30 L 60 58 L 101 30",
        "M 19 76 L 47 51",
        "M 101 76 L 73 51"
      ]
    },
    blume: {
      label: "die Blume",
      kind: "object",
      strokes: [
        "M 60 47 L 60 87",
        "M 60 72 C 47 68 43 60 49 58 C 55 57 59 64 60 72",
        "M 60 67 C 73 63 77 55 71 53 C 65 52 61 59 60 67",
        "M 60 32 C 66 32 69 36 69 40 C 69 45 65 48 60 48 C 55 48 51 45 51 40 C 51 35 55 32 60 32",
        "M 60 31 C 54 17 66 17 60 31",
        "M 69 37 C 83 31 82 44 69 42",
        "M 51 37 C 37 31 38 44 51 42",
        "M 65 46 C 74 58 62 61 58 48",
        "M 55 46 C 46 58 58 61 62 48"
      ]
    },
    schluessel: {
      label: "der Schlüssel",
      kind: "object",
      strokes: [
        "M 35 37 C 44 37 50 43 50 51 C 50 60 43 66 35 66 C 26 66 20 59 20 51 C 20 43 27 37 35 37",
        "M 50 51 L 99 51",
        "M 84 51 L 84 63",
        "M 94 51 L 94 61"
      ]
    },
    /* Spatial prepositions — clear visual diagrams */
    durch: {
      label: "сквозь / через",
      kind: "schema",
      strokes: [
        "M 52 20 L 68 20 L 68 80 L 52 80 Z",
        "M 16 50 L 102 50",
        "M 90 40 L 103 50 L 90 60"
      ]
    },
    ueber: {
      label: "над / через",
      kind: "schema",
      strokes: [
        "M 43 54 L 77 54 L 77 80 L 43 80 Z",
        "M 20 50 C 38 18 82 18 100 48",
        "M 89 44 L 101 49 L 97 36"
      ]
    },
    unter: {
      label: "под",
      kind: "schema",
      strokes: [
        "M 22 41 L 98 41",
        "M 32 41 L 32 52",
        "M 88 41 L 88 52",
        "M 60 61 C 66 61 70 65 70 71 C 70 77 66 81 60 81 C 54 81 50 77 50 71 C 50 65 54 61 60 61"
      ]
    },
    zwischen: {
      label: "между",
      kind: "schema",
      strokes: [
        "M 20 26 L 38 26 L 38 76 L 20 76 Z",
        "M 82 26 L 100 26 L 100 76 L 82 76 Z",
        "M 60 41 C 66 41 70 45 70 51 C 70 57 66 61 60 61 C 54 61 50 57 50 51 C 50 45 54 41 60 41"
      ]
    },
    in: {
      label: "внутрь / в",
      kind: "schema",
      strokes: [
        "M 34 38 L 34 78 L 86 78 L 86 38",
        "M 60 16 L 60 62",
        "M 50 51 L 60 63 L 70 51"
      ]
    },
    aus: {
      label: "из",
      kind: "schema",
      strokes: [
        "M 34 38 L 34 78 L 86 78 L 86 38",
        "M 60 64 L 60 18",
        "M 50 29 L 60 17 L 70 29"
      ]
    },
    auf: {
      label: "на (сверху)",
      kind: "schema",
      strokes: [
        "M 22 64 L 98 64",
        "M 32 64 L 32 76",
        "M 88 64 L 88 76",
        "M 60 36 C 67 36 72 41 72 48 C 72 55 67 60 60 60 C 53 60 48 55 48 48 C 48 41 53 36 60 36"
      ]
    },
    neben: {
      label: "рядом с",
      kind: "schema",
      strokes: [
        "M 24 34 L 58 34 L 58 72 L 24 72 Z",
        "M 84 44 C 91 44 96 49 96 56 C 96 63 91 68 84 68 C 77 68 72 63 72 56 C 72 49 77 44 84 44"
      ]
    },
    vor: {
      label: "перед",
      kind: "schema",
      strokes: [
        "M 52 24 L 92 24 L 92 74 L 52 74 Z",
        "M 30 58 C 36 58 41 63 41 69 C 41 75 36 80 30 80 C 24 80 19 75 19 69 C 19 63 24 58 30 58",
        "M 22 44 L 40 44",
        "M 34 38 L 41 44 L 34 50"
      ]
    },
    hinter: {
      label: "за / позади",
      kind: "schema",
      strokes: [
        "M 28 32 L 68 32 L 68 80 L 28 80 Z",
        "M 70 40 C 78 36 88 41 88 50 C 88 59 78 64 70 60",
        "M 76 24 L 94 24",
        "M 88 18 L 95 24 L 88 30"
      ]
    },
    um: {
      label: "вокруг",
      kind: "schema",
      strokes: [
        "M 47 40 L 73 40 L 73 64 L 47 64 Z",
        "M 30 52 C 30 28 90 28 90 52 C 90 76 34 76 30 57",
        "M 23 64 L 30 56 L 37 64"
      ]
    },
    entlang: {
      label: "вдоль",
      kind: "schema",
      strokes: [
        "M 16 64 L 104 64",
        "M 20 46 L 96 46",
        "M 86 37 L 97 46 L 86 55"
      ]
    },
    an: {
      label: "у / вплотную к",
      kind: "schema",
      strokes: [
        "M 64 22 L 88 22 L 88 78 L 64 78 Z",
        "M 52 40 C 58 40 63 45 63 51 C 63 57 58 62 52 62 C 46 62 41 57 41 51 C 41 45 46 40 52 40"
      ]
    },
    gegen: {
      label: "против / навстречу",
      kind: "schema",
      strokes: [
        "M 76 22 L 94 22 L 94 78 L 76 78 Z",
        "M 20 50 L 70 50",
        "M 59 40 L 71 50 L 59 60"
      ]
    },
    bis: {
      label: "до (границы)",
      kind: "schema",
      strokes: [
        "M 92 22 L 92 78",
        "M 18 50 L 85 50",
        "M 74 40 L 86 50 L 74 60"
      ]
    },
    ohne: {
      label: "без",
      kind: "schema",
      strokes: [
        "M 60 22 C 76 22 88 34 88 50 C 88 66 76 78 60 78 C 44 78 32 66 32 50 C 32 34 44 22 60 22",
        "M 39 71 L 81 29"
      ]
    },
    /* Antonyms & visual adjectives */
    gross: {
      label: "большой",
      kind: "schema",
      strokes: [
        "M 18 62 L 32 62 L 32 76 L 18 76 Z",
        "M 46 22 L 100 22 L 100 76 L 46 76 Z"
      ]
    },
    klein: {
      label: "маленький",
      kind: "schema",
      strokes: [
        "M 20 22 L 72 22 L 72 76 L 20 76 Z",
        "M 84 62 L 98 62 L 98 76 L 84 76 Z",
        "M 91 44 L 91 57",
        "M 86 52 L 91 58 L 96 52"
      ]
    },
    hoch: {
      label: "высокий / вверх",
      kind: "schema",
      strokes: [
        "M 24 80 L 96 80",
        "M 60 76 L 60 20",
        "M 48 33 L 60 19 L 72 33"
      ]
    },
    tief: {
      label: "глубокий / вниз",
      kind: "schema",
      strokes: [
        "M 24 22 L 96 22",
        "M 60 26 L 60 80",
        "M 48 67 L 60 81 L 72 67"
      ]
    },
    voll: {
      label: "полный",
      kind: "schema",
      strokes: [
        "M 38 24 L 42 80 L 78 80 L 82 24",
        "M 39 34 C 49 30 58 38 68 34 C 74 31 78 33 81 34",
        "M 43 48 L 77 48",
        "M 44 60 L 76 60",
        "M 45 71 L 75 71"
      ]
    },
    leer: {
      label: "пустой",
      kind: "schema",
      strokes: [
        "M 38 24 L 42 80 L 78 80 L 82 24",
        "M 44 24 C 52 20 68 20 76 24"
      ]
    },
    offen: {
      label: "открытый",
      kind: "schema",
      strokes: [
        "M 32 82 L 32 24 L 74 24 L 74 82",
        "M 32 24 L 58 33 L 58 88 L 32 82",
        "M 52 57 L 53 57"
      ]
    },
    geschlossen: {
      label: "закрытый",
      kind: "schema",
      strokes: [
        "M 38 22 L 82 22 L 82 82 L 38 82 Z",
        "M 72 52 L 73 52",
        "M 52 40 L 68 40 L 68 54 L 52 54 Z",
        "M 55 40 C 55 31 65 31 65 40"
      ]
    },
    schnell: {
      label: "быстрый",
      kind: "schema",
      strokes: [
        "M 18 36 L 44 36",
        "M 12 50 L 40 50",
        "M 18 64 L 44 64",
        "M 50 50 L 102 50",
        "M 86 35 L 103 50 L 86 65"
      ]
    },
    langsam: {
      label: "медленный",
      kind: "schema",
      strokes: [
        "M 24 68 L 92 68",
        "M 62 68 C 78 68 88 57 84 44 C 80 31 64 26 53 34 C 45 40 46 53 55 57 C 63 60 71 54 69 46 C 67 40 60 39 58 44",
        "M 34 68 C 30 58 26 54 21 52",
        "M 27 56 L 23 44",
        "M 33 58 L 31 45"
      ]
    },
    /* Basic action verb schemas */
    steigen: {
      label: "подниматься / расти",
      kind: "schema",
      strokes: [
        "M 18 78 L 42 78 L 42 60 L 66 60 L 66 42 L 90 42",
        "M 24 64 L 84 22",
        "M 70 22 L 85 21 L 80 35"
      ]
    },
    fallen: {
      label: "падать",
      kind: "schema",
      strokes: [
        "M 18 28 L 54 28",
        "M 58 32 C 74 34 80 50 80 76",
        "M 70 65 L 80 78 L 90 65"
      ]
    },
    oeffnen: {
      label: "открывать",
      kind: "schema",
      strokes: [
        "M 30 80 L 30 24 L 70 24 L 70 80",
        "M 30 24 L 54 32 L 54 86 L 30 80",
        "M 76 50 L 100 50",
        "M 90 41 L 101 50 L 90 59"
      ]
    },
    schliessen: {
      label: "закрывать",
      kind: "schema",
      strokes: [
        "M 32 80 L 32 24 L 72 24 L 72 80",
        "M 32 24 L 56 32 L 56 86 L 32 80",
        "M 100 50 L 76 50",
        "M 86 41 L 75 50 L 86 59"
      ]
    },
    geben: {
      label: "давать",
      kind: "schema",
      strokes: [
        "M 16 62 L 42 62 C 47 62 49 56 44 54 L 30 52",
        "M 52 44 L 80 44",
        "M 70 35 L 81 44 L 70 53",
        "M 86 38 L 104 38 L 104 56 L 86 56 Z"
      ]
    },
    nehmen: {
      label: "брать",
      kind: "schema",
      strokes: [
        "M 86 38 L 104 38 L 104 56 L 86 56 Z",
        "M 80 47 L 50 47",
        "M 60 38 L 49 47 L 60 56",
        "M 16 58 L 40 58 C 45 58 46 52 41 50 L 28 48"
      ]
    },
    schlafen: {
      label: "спать",
      kind: "schema",
      strokes: [
        "M 18 76 L 18 52",
        "M 18 68 L 102 68",
        "M 102 76 L 102 60",
        "M 24 62 C 29 56 40 56 45 62",
        "M 48 64 C 66 56 86 58 98 64",
        "M 62 44 L 74 44 L 62 54 L 74 54",
        "M 78 26 L 94 26 L 78 40 L 94 40"
      ]
    }
  };

  /* Common German inflections, plurals, diminutives, and close synonyms */
  const ALIASES = {
    hauses: "haus",
    haeuser: "haus",
    haeusern: "haus",
    haeuschen: "haus",
    katzen: "katze",
    kater: "katze",
    sonnen: "sonne",
    baeume: "baum",
    baeumen: "baum",
    baumes: "baum",
    buecher: "buch",
    buechern: "buch",
    buches: "buch",
    bruecken: "bruecke",
    berge: "berg",
    bergen: "berg",
    berges: "berg",
    gebirge: "berg",
    schiffe: "schiff",
    schiffen: "schiff",
    schiffes: "schiff",
    boot: "schiff",
    boote: "schiff",
    voegel: "vogel",
    voegeln: "vogel",
    vogels: "vogel",
    brote: "brot",
    broten: "brot",
    brotes: "brot",
    broetchen: "brot",
    hunde: "hund",
    hunden: "hund",
    hundes: "hund",
    wassers: "wasser",
    fluss: "wasser",
    fluesse: "wasser",
    meer: "wasser",
    meere: "wasser",
    flugzeuge: "flugzeug",
    flugzeugen: "flugzeug",
    aepfel: "apfel",
    aepfeln: "apfel",
    apfels: "apfel",
    tassen: "tasse",
    kaffee: "tasse",
    tee: "tasse",
    briefe: "brief",
    briefen: "brief",
    briefes: "brief",
    blumen: "blume",
    schluesseln: "schluessel",
    schluessels: "schluessel",
    durchs: "durch",
    uebers: "ueber",
    unters: "unter",
    ins: "in",
    im: "in",
    aufs: "auf",
    vors: "vor",
    hinters: "hinter",
    ums: "um",
    am: "an",
    ans: "an",
    groesser: "gross",
    groesste: "gross",
    groessten: "gross",
    kleiner: "klein",
    kleinste: "klein",
    hoeher: "hoch",
    hoechste: "hoch",
    tiefer: "tief",
    voller: "voll",
    leere: "leer",
    offene: "offen",
    offenen: "offen",
    schneller: "schnell",
    langsamer: "langsam",
    steigt: "steigen",
    stieg: "steigen",
    gestiegen: "steigen",
    faellt: "fallen",
    fiel: "fallen",
    gefallen: "fallen",
    oeffnet: "oeffnen",
    geoeffnet: "oeffnen",
    schliesst: "schliessen",
    gibt: "geben",
    gab: "geben",
    gegeben: "geben",
    nimmt: "nehmen",
    nahm: "nehmen",
    genommen: "nehmen",
    schlaeft: "schlafen",
    schlief: "schlafen",
    geschlafen: "schlafen",
    schlaf: "schlafen"
  };

  function normalizeKey(raw) {
    return String(raw || "")
      .trim()
      .replace(ARTICLES_RE, "")
      .replace(/[.,;:!?()[\]«»„“"']/g, "")
      .trim()
      .toLowerCase()
      .replace(/ä/g, "ae")
      .replace(/ö/g, "oe")
      .replace(/ü/g, "ue")
      .replace(/ß/g, "ss");
  }

  function resolve(term, lemma) {
    const candidates = [lemma, term];
    for (const candidate of candidates) {
      if (!candidate) continue;
      // Handle multi-word lemmas like "der Baum, die Bäume" -> take first item
      const primary = String(candidate).split(/[,;/]/)[0];
      const key = normalizeKey(primary);
      if (!key) continue;
      const mapped = Object.prototype.hasOwnProperty.call(SKETCHES, key)
        ? key
        : Object.prototype.hasOwnProperty.call(ALIASES, key)
          ? ALIASES[key]
          : null;
      if (mapped && SKETCHES[mapped]) {
        return { key: mapped, ...SKETCHES[mapped] };
      }
    }
    return null;
  }

  function register(key, entry, aliases = []) {
    const norm = normalizeKey(key);
    if (!norm || !entry || !Array.isArray(entry.strokes) || !entry.strokes.length) return false;
    SKETCHES[norm] = {
      label: String(entry.label || key),
      kind: entry.kind === "schema" ? "schema" : "object",
      strokes: entry.strokes.filter(s => typeof s === "string" && s.trim().length > 0)
    };
    for (const alias of aliases) {
      const a = normalizeKey(alias);
      if (a && a !== norm) ALIASES[a] = norm;
    }
    return true;
  }

  function createSvgEl(tag, attrs = {}) {
    const el = document.createElementNS(SVG_NS, tag);
    for (const [k, v] of Object.entries(attrs)) {
      el.setAttribute(k, String(v));
    }
    return el;
  }

  function createPenGroup() {
    const pen = createSvgEl("g", { class: "lr-word-sketch-pen", "aria-hidden": "true" });
    // Minimal crisp pen nib pointing at (0, 0)
    pen.append(
      createSvgEl("path", {
        d: "M 0 0 L 4 -11 L 12 -19 L 17 -14 L 9 -6 Z",
        fill: "#ffffff",
        stroke: "#1b1f24",
        "stroke-width": "1.6",
        "stroke-linejoin": "round"
      }),
      createSvgEl("circle", { cx: "0", cy: "0", r: "1.6", fill: "#1b1f24" })
    );
    return pen;
  }

  function animateStrokes(svg, paths, pen, token) {
    const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
    const canMeasure = paths.length > 0 && typeof paths[0].getTotalLength === "function";

    if (reduced || !canMeasure) {
      for (const path of paths) {
        path.style.strokeDasharray = "";
        path.style.strokeDashoffset = "";
      }
      pen.classList.remove("is-active");
      return;
    }

    const lengths = paths.map(p => {
      try {
        return Math.max(1, p.getTotalLength());
      } catch (_) {
        return 60;
      }
    });

    for (let i = 0; i < paths.length; i++) {
      paths[i].style.strokeDasharray = String(lengths[i]);
      paths[i].style.strokeDashoffset = String(lengths[i]);
    }

    const PAUSE_MS = 55;
    let index = 0;
    let startedAt = 0;
    let pausingUntil = 0;
    pen.classList.add("is-active");

    function frame(now) {
      if (token.cancelled || !svg.isConnected) {
        pen.classList.remove("is-active");
        return;
      }
      if (pausingUntil && now < pausingUntil) {
        requestAnimationFrame(frame);
        return;
      }
      if (index >= paths.length) {
        pen.classList.remove("is-active");
        return;
      }

      const path = paths[index];
      const len = lengths[index];
      // Faster for tiny strokes (dots/eyes), steady pace for longer outlines
      const duration = Math.max(90, Math.min(340, len * 2.2));
      if (!startedAt) startedAt = now;

      const t = Math.min(1, (now - startedAt) / duration);
      // Gentle ease-in-out
      const eased = t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
      path.style.strokeDashoffset = String(len * (1 - eased));

      if (typeof path.getPointAtLength === "function") {
        try {
          const pt = path.getPointAtLength(len * eased);
          pen.setAttribute("transform", "translate(" + pt.x.toFixed(1) + " " + pt.y.toFixed(1) + ")");
        } catch (_) {
          // Ignore measurement errors in minimal DOM implementations
        }
      }

      if (t >= 1) {
        path.style.strokeDashoffset = "0";
        index += 1;
        startedAt = 0;
        pausingUntil = now + PAUSE_MS;
      }
      requestAnimationFrame(frame);
    }

    requestAnimationFrame(frame);
  }

  function buildFigure(sketch) {
    const figure = document.createElement("figure");
    figure.id = "lr-word-sketch";
    figure.className = "lr-word-sketch";
    figure.dataset.sketchKey = sketch.key;
    figure.dataset.sketchKind = sketch.kind;

    const stage = document.createElement("div");
    stage.className = "lr-word-sketch-stage";
    stage.title = "Нажми, чтобы нарисовать ещё раз";

    const svg = createSvgEl("svg", {
      class: "lr-word-sketch-svg",
      viewBox: "0 0 120 100",
      role: "img",
      "aria-label": (sketch.kind === "schema" ? "Схема: " : "Рисунок: ") + sketch.label
    });

    const paths = sketch.strokes.map(d => {
      const p = createSvgEl("path", { class: "lr-word-sketch-stroke", d });
      svg.append(p);
      return p;
    });

    const pen = createPenGroup();
    svg.append(pen);
    stage.append(svg);

    const footer = document.createElement("figcaption");
    footer.className = "lr-word-sketch-footer";

    const caption = document.createElement("span");
    caption.className = "lr-word-sketch-caption";
    caption.textContent = sketch.kind === "schema" ? "Схема · " + sketch.label : "Набросок · " + sketch.label;

    const replay = document.createElement("button");
    replay.type = "button";
    replay.className = "lr-word-sketch-replay";
    replay.textContent = "Ещё раз";

    let animToken = { cancelled: false };
    const play = () => {
      animToken.cancelled = true;
      animToken = { cancelled: false };
      animateStrokes(svg, paths, pen, animToken);
    };

    stage.addEventListener("click", play);
    replay.addEventListener("click", play);

    footer.append(caption, replay);
    figure.append(stage, footer);

    return { figure, play, stop: () => { animToken.cancelled = true; } };
  }

  function readDetailWord(detail) {
    const term = detail.querySelector(".term")?.textContent?.trim() || "";
    const lemmaLabel = [...detail.querySelectorAll(".label")]
      .find(el => el.textContent.trim() === "Начальная форма");
    const lemmaRaw = lemmaLabel?.nextElementSibling?.textContent?.trim() || "";
    const lemma = /^(?:не определена|не определено)$/i.test(lemmaRaw) ? "" : lemmaRaw;
    return { term, lemma };
  }

  const PACK_REMOTE = "https://raw.githubusercontent.com/ElzoMone/Langrad/main/public/word-sketches.json";
  const SAFE_PATH_RE = /^[MLCQTSHVZAmlcqtshvza0-9.,\s-]+$/;
  let packLoaded = false;

  function applyPack(data) {
    if (!data || typeof data !== "object" || typeof data.sketches !== "object") return 0;
    let added = 0;
    for (const [rawKey, entry] of Object.entries(data.sketches)) {
      const norm = normalizeKey(rawKey);
      if (!norm || Object.prototype.hasOwnProperty.call(SKETCHES, norm)) continue;
      if (!entry || !Array.isArray(entry.strokes) || !entry.strokes.length) continue;
      const safeStrokes = entry.strokes.filter(s => typeof s === "string" && SAFE_PATH_RE.test(s));
      if (!safeStrokes.length) continue;
      SKETCHES[norm] = {
        label: String(entry.label || rawKey),
        kind: entry.kind === "schema" ? "schema" : "object",
        strokes: safeStrokes
      };
      added += 1;
    }
    if (data.aliases && typeof data.aliases === "object") {
      for (const [rawAlias, rawTarget] of Object.entries(data.aliases)) {
        const a = normalizeKey(rawAlias);
        const t = normalizeKey(rawTarget);
        if (a && t && a !== t && Object.prototype.hasOwnProperty.call(SKETCHES, t) &&
            !Object.prototype.hasOwnProperty.call(SKETCHES, a) &&
            !Object.prototype.hasOwnProperty.call(ALIASES, a)) {
          ALIASES[a] = t;
        }
      }
    }
    return added;
  }

  async function loadPack(onReady) {
    if (packLoaded || typeof fetch !== "function") return;
    packLoaded = true;
    const urls = location.hostname === "langrad.vercel.app"
      ? [PACK_REMOTE, "/word-sketches.json"]
      : ["/word-sketches.json", "/public/word-sketches.json", PACK_REMOTE];
    for (const url of urls) {
      try {
        const res = await fetch(url, { credentials: "omit", signal: AbortSignal.timeout(7000) });
        if (!res.ok) continue;
        const data = await res.json();
        if (applyPack(data) > 0 && typeof onReady === "function") onReady();
        return;
      } catch (_) {
        // Try next source; built-in starter pack always works offline.
      }
    }
  }

  function mount() {
    const detail = document.getElementById("detail");
    if (!detail) return;

    let currentStop = null;
    let lastSignature = "";
    let pending = false;

    function sync() {
      const { term, lemma } = readDetailWord(detail);
      const existing = detail.querySelector("#lr-word-sketch");
      if (!term) {
        if (currentStop) { currentStop(); currentStop = null; }
        if (existing) existing.remove();
        lastSignature = "";
        return;
      }

      const sketch = resolve(term, lemma);
      const signature = term + "|" + lemma + "|" + (sketch ? sketch.key : "");
      if (signature === lastSignature && (!sketch || existing)) return;
      lastSignature = signature;

      if (currentStop) { currentStop(); currentStop = null; }
      if (existing) existing.remove();
      if (!sketch) return;

      const built = buildFigure(sketch);
      currentStop = built.stop;

      const translation = detail.querySelector(".translation");
      if (translation) {
        translation.after(built.figure);
      } else {
        const termEl = detail.querySelector(".term");
        if (termEl) termEl.after(built.figure);
        else detail.prepend(built.figure);
      }
      built.play();
    }

    function schedule() {
      if (pending) return;
      pending = true;
      queueMicrotask(() => {
        pending = false;
        sync();
      });
    }

    const observer = new MutationObserver(schedule);
    observer.observe(detail, { subtree: true, childList: true, characterData: true });
    sync();
    loadPack(() => {
      lastSignature = "";
      sync();
    });

    window.langradWordSketch = {
      resolve,
      register,
      applyPack,
      hasSketch: (term, lemma) => Boolean(resolve(term, lemma)),
      listKeys: () => Object.keys(SKETCHES),
      refresh: sync
    };
  }

  if (typeof module === "object" && module.exports) {
    module.exports = { normalizeKey, resolve, register, applyPack, SKETCHES, ALIASES };
  } else if (typeof document !== "undefined") {
    mount();
  }
})();
