/* Word sketch step 1 regression test (zero external dependencies).
 * Run: node tests/word-sketch.cjs
 */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const sketch = require(path.join(__dirname, "..", "word-sketch.js"));

// 1. Concrete starter words resolve directly and via lemma / inflections
for (const [term, lemma, expectedKey] of [
  ["Haus", "das Haus", "haus"],
  ["Häusern", "", "haus"],
  ["Katze", "die Katze", "katze"],
  ["Sonne", "", "sonne"],
  ["Bäume", "der Baum", "baum"],
  ["Büchern", "", "buch"],
  ["Brücke", "die Brücke", "bruecke"],
  ["Flugzeug", "", "flugzeug"]
]) {
  const result = sketch.resolve(term, lemma);
  assert.ok(result, `Expected sketch for ${term}`);
  assert.equal(result.key, expectedKey);
  assert.equal(result.kind, "object");
  assert.ok(result.strokes.length >= 3, `Expected multi-stroke drawing for ${term}`);
}

// 2. Spatial prepositions resolve as diagram schemas
for (const [term, expectedKey] of [
  ["durch", "durch"],
  ["durchs", "durch"],
  ["über", "ueber"],
  ["unter", "unter"],
  ["zwischen", "zwischen"],
  ["in", "in"],
  ["aus", "aus"]
]) {
  const result = sketch.resolve(term, "");
  assert.ok(result, `Expected schema for preposition ${term}`);
  assert.equal(result.key, expectedKey);
  assert.equal(result.kind, "schema");
  assert.ok(result.strokes.length >= 3);
}

// 3. Abstract words and compound words without direct entry return null (no misleading doodle)
for (const word of ["Versorgung", "Luftbrücke", "obwohl", "weil", "jedoch", "Eigentlich", "zu"]) {
  assert.equal(sketch.resolve(word, ""), null, `Abstract/unmapped word "${word}" should not show a sketch`);
}

// 4. All SVG paths use safe M/L/C/Z path commands only (no HTML/script injection)
for (const [key, item] of Object.entries(sketch.SKETCHES)) {
  assert.ok(item.strokes.length > 0, `Empty strokes for ${key}`);
  for (const d of item.strokes) {
    assert.match(d, /^[MLCQTSHVZAmlcqtshvza0-9.,\s-]+$/, `Unexpected path syntax in ${key}: ${d}`);
  }
}

// 5. Load external Quick, Draw! + OpenMoji pack and verify coverage + safe paths
const packPath = path.join(__dirname, "..", "public", "word-sketches.json");
const pack = JSON.parse(fs.readFileSync(packPath, "utf8"));
const addedCount = sketch.applyPack(pack);
assert.ok(addedCount >= 650, `Expected >=650 sketches loaded from enriched pack, got ${addedCount}`);

for (const [term, expectedKey] of [
  ["Fahrrad", "fahrrad"],
  ["Fahrräder", "fahrrad"],
  ["Schmetterling", "schmetterling"],
  ["Gitarre", "gitarre"],
  ["Züge", "zug"],
  ["Regenschirm", "regenschirm"],
  ["Fuchs", "fuchs"],
  ["Vulkan", "vulkan"],
  ["Rakete", "rakete"],
  ["Geschenk", "geschenk"],
  ["Zeitung", "zeitung"],
  ["Käse", "kaese"],
  ["auf", "auf"],
  ["hinter", "hinter"],
  ["neben", "neben"],
  ["entlang", "entlang"],
  ["steigen", "steigen"],
  ["stieg", "steigen"],
  ["fallen", "fallen"],
  ["öffnen", "oeffnen"],
  ["geben", "geben"],
  ["nimmt", "nehmen"],
  ["groß", "gross"],
  ["voll", "voll"],
  ["leer", "leer"],
  ["schnell", "schnell"],
  ["langsam", "langsam"]
]) {
  const result = sketch.resolve(term, "");
  assert.ok(result, `Expected sketch for ${term}`);
  assert.equal(result.key, expectedKey);
}

// 6. Extensibility: register() adds new sketches cleanly
assert.equal(
  sketch.register("Zukunftssymbol", { label: "test", kind: "object", strokes: ["M 60 15 L 70 80"] }, ["Zukunftssymbole"]),
  true
);
assert.equal(sketch.resolve("Zukunftssymbole", "")?.key, "zukunftssymbol");

// 7. index.html and sw.js include word-sketch assets without breaking earlier script blocks
const html = fs.readFileSync(path.join(__dirname, "..", "index.html"), "utf8");
assert.ok(html.includes('<link rel="stylesheet" href="/word-sketch.css">'));
assert.ok(html.includes('<script defer src="/word-sketch.js"></script>'));
const sw = fs.readFileSync(path.join(__dirname, "..", "sw.js"), "utf8");
assert.ok(sw.includes('"/word-sketch.css"'));
assert.ok(sw.includes('"/word-sketch.js"'));
assert.ok(sw.includes('"/word-sketches.json"'));

console.log(`PASS word-sketch (${Object.keys(sketch.SKETCHES).length} sketches, ${Object.keys(sketch.ALIASES).length} aliases verified)`);
