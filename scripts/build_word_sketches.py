"""Build a compact German word-sketch pack from Google Quick, Draw! (CC BY 4.0).

Uses HTTP Range requests to fetch only the first ~48 KB of each simplified
Quick, Draw! NDJSON file, selects one clean recognized human drawing per
category, normalizes it into viewBox 0 0 120 100 SVG path strokes, and maps
it to German lemmas + common inflections/synonyms.
"""
import argparse
import json
import math
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

BASE_URL = "https://storage.googleapis.com/quickdraw_dataset/full/simplified/"
USER_AGENT = "LangradSketches/1.0 (https://github.com/ElzoMone/Langrad)"
RANGE_BYTES = 49152

# Curated Quick, Draw! category -> (primary German key, German label, aliases/inflections)
# Focused on clear, concrete German vocabulary useful for A1-C1 reading.
CATEGORIES = {
    "airplane": ("flugzeug", "das Flugzeug", ["Flugzeuge", "Flugzeugen", "Flugzeugs", "Flieger"]),
    "alarm clock": ("wecker", "der Wecker", ["Weckern", "Weckers"]),
    "ambulance": ("krankenwagen", "der Krankenwagen", ["Rettungswagen"]),
    "angel": ("engel", "der Engel", ["Engeln", "Engels"]),
    "ant": ("ameise", "die Ameise", ["Ameisen"]),
    "anvil": ("amboss", "der Amboss", []),
    "apple": ("apfel", "der Apfel", ["Äpfel", "Äpfeln", "Apfels"]),
    "arm": ("arm", "der Arm", ["Arme", "Armen", "Armes"]),
    "axe": ("axt", "die Axt", ["Äxte", "Beil"]),
    "backpack": ("rucksack", "der Rucksack", ["Rucksäcke", "Rucksäcken"]),
    "banana": ("banane", "die Banane", ["Bananen"]),
    "bandage": ("pflaster", "das Pflaster", ["Verband"]),
    "barn": ("scheune", "die Scheune", ["Scheunen"]),
    "basket": ("korb", "der Korb", ["Körbe", "Körben", "Körbchen"]),
    "bat": ("fledermaus", "die Fledermaus", ["Fledermäuse"]),
    "bathtub": ("badewanne", "die Badewanne", ["Badewannen", "Wanne"]),
    "beach": ("strand", "der Strand", ["Strände", "Stränden", "Strandes"]),
    "bear": ("baer", "der Bär", ["Bären"]),
    "beard": ("bart", "der Bart", ["Bärte", "Bärten"]),
    "bed": ("bett", "das Bett", ["Betten", "Bettes", "Bettchen"]),
    "bee": ("biene", "die Biene", ["Bienen", "Wespe"]),
    "belt": ("guertel", "der Gürtel", ["Gürteln"]),
    "bench": ("bank", "die Bank", ["Bänke", "Bänken", "Parkbank"]),
    "bicycle": ("fahrrad", "das Fahrrad", ["Fahrräder", "Fahrrädern", "Rad"]),
    "binoculars": ("fernglas", "das Fernglas", ["Ferngläser"]),
    "bird": ("vogel", "der Vogel", ["Vögel", "Vögeln", "Vogels"]),
    "birthday cake": ("torte", "die Torte", ["Torten", "Kuchen", "Geburtstagstorte"]),
    "book": ("buch", "das Buch", ["Bücher", "Büchern", "Buches"]),
    "boomerang": ("bumerang", "der Bumerang", []),
    "bowtie": ("fliege", "die Fliege", ["Schleife"]),
    "bracelet": ("armband", "das Armband", ["Armbänder"]),
    "brain": ("gehirn", "das Gehirn", ["Gehirne", "Hirn"]),
    "bread": ("brot", "das Brot", ["Brote", "Broten", "Brotes", "Brötchen"]),
    "bridge": ("bruecke", "die Brücke", ["Brücken"]),
    "broccoli": ("brokkoli", "der Brokkoli", []),
    "broom": ("besen", "der Besen", []),
    "bucket": ("eimer", "der Eimer", ["Eimern"]),
    "bus": ("bus", "der Bus", ["Busse", "Bussen", "Autobus"]),
    "bush": ("busch", "der Busch", ["Büsche", "Büschen", "Strauch"]),
    "butterfly": ("schmetterling", "der Schmetterling", ["Schmetterlinge", "Schmetterlingen"]),
    "cactus": ("kaktus", "der Kaktus", ["Kakteen"]),
    "cake": ("kuchen", "der Kuchen", []),
    "calculator": ("taschenrechner", "der Taschenrechner", ["Rechner"]),
    "calendar": ("kalender", "der Kalender", ["Kalendern"]),
    "camel": ("kamel", "das Kamel", ["Kamele", "Kamelen"]),
    "camera": ("kamera", "die Kamera", ["Kameras", "Fotoapparat"]),
    "campfire": ("lagerfeuer", "das Lagerfeuer", ["Feuer"]),
    "candle": ("kerze", "die Kerze", ["Kerzen"]),
    "cannon": ("kanone", "die Kanone", ["Kanonen"]),
    "canoe": ("kanu", "das Kanu", ["Kanus", "Ruderboot"]),
    "car": ("auto", "das Auto", ["Autos", "Wagen", "Pkw"]),
    "carrot": ("karotte", "die Karotte", ["Karotten", "Möhre", "Möhren"]),
    "castle": ("schloss", "das Schloss", ["Schlösser", "Schlössern", "Burg", "Burgen"]),
    "cat": ("katze", "die Katze", ["Katzen", "Kater", "Kätzchen"]),
    "cello": ("cello", "das Cello", ["Celli"]),
    "chair": ("stuhl", "der Stuhl", ["Stühle", "Stühlen", "Stuhls", "Sessel"]),
    "chandelier": ("kronleuchter", "der Kronleuchter", ["Leuchter"]),
    "church": ("kirche", "die Kirche", ["Kirchen", "Dom", "Kathedrale"]),
    "circle": ("kreis", "der Kreis", ["Kreise", "Kreisen"]),
    "clarinet": ("klarinette", "die Klarinette", ["Flöte"]),
    "clock": ("uhr", "die Uhr", ["Uhren", "Wanduhr"]),
    "cloud": ("wolke", "die Wolke", ["Wolken", "Gewölk"]),
    "coffee cup": ("tasse", "die Tasse", ["Tassen", "Kaffee", "Tee", "Becher"]),
    "compass": ("kompass", "der Kompass", ["Kompasse"]),
    "computer": ("computer", "der Computer", ["Computern", "Bildschirm", "Monitor"]),
    "cookie": ("keks", "der Keks", ["Kekse", "Keksen", "Plätzchen"]),
    "couch": ("sofa", "das Sofa", ["Sofas", "Couch"]),
    "cow": ("kuh", "die Kuh", ["Kühe", "Kühen", "Rind"]),
    "crab": ("krabbe", "die Krabbe", ["Krabben", "Krebs"]),
    "crayon": ("buntstift", "der Buntstift", ["Buntstifte", "Stift"]),
    "crocodile": ("krokodil", "das Krokodil", ["Krokodile"]),
    "crown": ("krone", "die Krone", ["Kronen"]),
    "cruise ship": ("schiff", "das Schiff", ["Schiffe", "Schiffen", "Schiffes", "Dampfer"]),
    "cup": ("becher", "der Becher", ["Trinkglas"]),
    "diamond": ("diamant", "der Diamant", ["Diamanten", "Edelstein"]),
    "dog": ("hund", "der Hund", ["Hunde", "Hunden", "Hundes", "Hündchen"]),
    "dolphin": ("delfin", "der Delfin", ["Delfine", "Delphin"]),
    "donut": ("donut", "der Donut", ["Donuts", "Krapfen"]),
    "door": ("tuer", "die Tür", ["Türen", "Türe", "Tor"]),
    "dragon": ("drache", "der Drache", ["Drachen"]),
    "dresser": ("kommode", "die Kommode", ["Kommoden", "Schrank"]),
    "drill": ("bohrmaschine", "die Bohrmaschine", ["Bohrer"]),
    "drums": ("trommel", "die Trommel", ["Trommeln", "Schlagzeug"]),
    "duck": ("ente", "die Ente", ["Enten"]),
    "dumbbell": ("hantel", "die Hantel", ["Hanteln"]),
    "ear": ("ohr", "das Ohr", ["Ohren", "Ohres"]),
    "elephant": ("elefant", "der Elefant", ["Elefanten"]),
    "envelope": ("brief", "der Brief", ["Briefe", "Briefen", "Briefes", "Umschlag"]),
    "eraser": ("radiergummi", "der Radiergummi", []),
    "eye": ("auge", "das Auge", ["Augen", "Auges"]),
    "eyeglasses": ("brille", "die Brille", ["Brillen"]),
    "face": ("gesicht", "das Gesicht", ["Gesichter", "Gesichtern"]),
    "fan": ("ventilator", "der Ventilator", ["Fächer"]),
    "feather": ("feder", "die Feder", ["Federn"]),
    "fence": ("zaun", "der Zaun", ["Zäune", "Zäunen"]),
    "finger": ("finger", "der Finger", ["Fingern"]),
    "fire hydrant": ("hydrant", "der Hydrant", []),
    "fireplace": ("kamin", "der Kamin", ["Kamine", "Ofen"]),
    "firetruck": ("feuerwehr", "die Feuerwehr", ["Feuerwehrauto"]),
    "fish": ("fisch", "der Fisch", ["Fische", "Fischen", "Fisches"]),
    "flamingo": ("flamingo", "der Flamingo", ["Flamingos"]),
    "flashlight": ("taschenlampe", "die Taschenlampe", ["Taschenlampen"]),
    "flip flops": ("sandale", "die Sandale", ["Sandalen"]),
    "flower": ("blume", "die Blume", ["Blumen", "Blüte", "Blüten"]),
    "flying saucer": ("ufo", "das UFO", []),
    "foot": ("fuss", "der Fuß", ["Füße", "Füßen", "Fußes"]),
    "fork": ("gabel", "die Gabel", ["Gabeln"]),
    "frog": ("frosch", "der Frosch", ["Frösche", "Fröschen"]),
    "frying pan": ("pfanne", "die Pfanne", ["Pfannen", "Bratpfanne"]),
    "garden": ("garten", "der Garten", ["Gärten", "Gartens"]),
    "giraffe": ("giraffe", "die Giraffe", ["Giraffen"]),
    "goatee": ("ziegenbart", "der Ziegenbart", []),
    "grapes": ("traube", "die Traube", ["Trauben", "Weintraube", "Weintrauben"]),
    "grass": ("gras", "das Gras", ["Gräser", "Wiese", "Rasen"]),
    "guitar": ("gitarre", "die Gitarre", ["Gitarren"]),
    "hamburger": ("burger", "der Burger", ["Hamburger"]),
    "hammer": ("hammer", "der Hammer", ["Hämmer", "Hämmern"]),
    "hand": ("hand", "die Hand", ["Hände", "Händen"]),
    "harp": ("harfe", "die Harfe", ["Harfen"]),
    "hat": ("hut", "der Hut", ["Hüte", "Hüten", "Mütze", "Kappe"]),
    "headphones": ("kopfhoerer", "der Kopfhörer", ["Kopfhörern"]),
    "hedgehog": ("igel", "der Igel", ["Igeln"]),
    "helicopter": ("hubschrauber", "der Hubschrauber", ["Helikopter"]),
    "helmet": ("helm", "der Helm", ["Helme", "Helmen"]),
    "hexagon": ("sechseck", "das Sechseck", []),
    "hockey stick": ("schlaeger", "der Schläger", []),
    "horse": ("pferd", "das Pferd", ["Pferde", "Pferden", "Pferdes", "Ross"]),
    "hospital": ("krankenhaus", "das Krankenhaus", ["Krankenhäuser", "Klinik"]),
    "hot air balloon": ("ballon", "der Ballon", ["Ballons", "Heißluftballon", "Luftballon"]),
    "hot dog": ("wuerstchen", "das Würstchen", ["Wurst", "Würste"]),
    "hourglass": ("sanduhr", "die Sanduhr", ["Sanduhren"]),
    "house": ("haus", "das Haus", ["Häuser", "Häusern", "Hauses", "Häuschen", "Gebäude", "Hütte"]),
    "house plant": ("pflanze", "die Pflanze", ["Pflanzen", "Topfpflanze"]),
    "hurricane": ("wirbelsturm", "der Wirbelsturm", ["Sturm", "Orkan"]),
    "ice cream": ("eis", "das Eis", ["Speiseeis", "Eistüte"]),
    "jacket": ("jacke", "die Jacke", ["Jacken", "Mantel", "Mäntel"]),
    "jail": ("gefaengnis", "das Gefängnis", ["Gefängnisse", "Zelle"]),
    "kangaroo": ("kaenguru", "das Känguru", ["Kängurus"]),
    "key": ("schluessel", "der Schlüssel", ["Schlüsseln", "Schlüssels"]),
    "keyboard": ("tastatur", "die Tastatur", ["Tastaturen"]),
    "knee": ("knie", "das Knie", ["Knien"]),
    "knife": ("messer", "das Messer", ["Messern"]),
    "ladder": ("leiter", "die Leiter", ["Leitern"]),
    "lantern": ("laterne", "die Laterne", ["Laternen", "Lampe"]),
    "laptop": ("laptop", "der Laptop", ["Laptops", "Notebook"]),
    "leaf": ("blatt", "das Blatt", ["Blätter", "Blättern", "Laub"]),
    "leg": ("bein", "das Bein", ["Beine", "Beinen", "Beines"]),
    "light bulb": ("gluehbirne", "die Glühbirne", ["Glühbirnen", "Birne", "Licht"]),
    "lighter": ("feuerzeug", "das Feuerzeug", ["Feuerzeuge"]),
    "lighthouse": ("leuchtturm", "der Leuchtturm", ["Leuchttürme", "Turm", "Türme"]),
    "lightning": ("blitz", "der Blitz", ["Blitze", "Blitzen", "Gewitter"]),
    "lion": ("loewe", "der Löwe", ["Löwen"]),
    "lipstick": ("lippenstift", "der Lippenstift", []),
    "lobster": ("hummer", "der Hummer", []),
    "lollipop": ("lutscher", "der Lutscher", ["Lolli"]),
    "mailbox": ("briefkasten", "der Briefkasten", ["Briefkästen"]),
    "map": ("karte", "die Karte", ["Karten", "Landkarte", "Stadtplan"]),
    "matches": ("streichholz", "das Streichholz", ["Streichhölzer"]),
    "megaphone": ("megafon", "das Megafon", ["Lautsprecher"]),
    "mermaid": ("meerjungfrau", "die Meerjungfrau", ["Nixe"]),
    "microphone": ("mikrofon", "das Mikrofon", ["Mikrofone", "Mikro"]),
    "microwave": ("mikrowelle", "die Mikrowelle", []),
    "monkey": ("affe", "der Affe", ["Affen"]),
    "moon": ("mond", "der Mond", ["Monde", "Mondes"]),
    "mosquito": ("muecke", "die Mücke", ["Mücken"]),
    "motorbike": ("motorrad", "das Motorrad", ["Motorräder"]),
    "mountain": ("berg", "der Berg", ["Berge", "Bergen", "Berges", "Gebirge", "Gipfel"]),
    "mouse": ("maus", "die Maus", ["Mäuse", "Mäusen"]),
    "moustache": ("schnurrbart", "der Schnurrbart", []),
    "mouth": ("mund", "der Mund", ["Münder", "Lippe", "Lippen"]),
    "mug": ("krug", "der Krug", ["Krüge"]),
    "mushroom": ("pilz", "der Pilz", ["Pilze", "Pilzen"]),
    "nail": ("nagel", "der Nagel", ["Nägel", "Nägeln"]),
    "necklace": ("kette", "die Kette", ["Ketten", "Halskette"]),
    "nose": ("nase", "die Nase", ["Nasen"]),
    "ocean": ("meer", "das Meer", ["Meere", "Meeren", "Ozean", "See", "Welle", "Wellen", "Wasser"]),
    "octagon": ("achteck", "das Achteck", []),
    "octopus": ("tintenfisch", "der Tintenfisch", ["Krake", "Oktopus"]),
    "onion": ("zwiebel", "die Zwiebel", ["Zwiebeln"]),
    "oven": ("backofen", "der Backofen", ["Herd"]),
    "owl": ("eule", "die Eule", ["Eulen"]),
    "paintbrush": ("pinsel", "der Pinsel", ["Pinseln"]),
    "palm tree": ("palme", "die Palme", ["Palmen"]),
    "panda": ("panda", "der Panda", ["Pandas"]),
    "pants": ("hose", "die Hose", ["Hosen"]),
    "paper clip": ("bueroklammer", "die Büroklammer", ["Klammer"]),
    "parachute": ("fallschirm", "der Fallschirm", ["Fallschirme"]),
    "parrot": ("papagei", "der Papagei", ["Papageien"]),
    "passport": ("pass", "der Pass", ["Pässe", "Reisepass"]),
    "peanut": ("erdnuss", "die Erdnuss", ["Erdnüsse", "Nuss", "Nüsse"]),
    "pear": ("birne", "die Birne", ["Birnen"]),
    "peas": ("erbse", "die Erbse", ["Erbsen"]),
    "pencil": ("bleistift", "der Bleistift", ["Bleistifte", "Kugelschreiber"]),
    "penguin": ("pinguin", "der Pinguin", ["Pinguine"]),
    "piano": ("klavier", "das Klavier", ["Klaviere", "Flügel"]),
    "pickup truck": ("lastwagen", "der Lastwagen", ["Lkw", "Transporter"]),
    "picture frame": ("rahmen", "der Rahmen", ["Bilderrahmen", "Bild", "Gemälde"]),
    "pig": ("schwein", "das Schwein", ["Schweine", "Schweinen", "Ferkel"]),
    "pillow": ("kissen", "das Kissen", ["Kopfkissen"]),
    "pineapple": ("ananas", "die Ananas", []),
    "pizza": ("pizza", "die Pizza", ["Pizzen"]),
    "pliers": ("zange", "die Zange", ["Zangen"]),
    "police car": ("polizei", "die Polizei", ["Polizeiauto", "Streifenwagen"]),
    "pond": ("teich", "der Teich", ["Teiche", "Tümpel"]),
    "pool": ("schwimmbad", "das Schwimmbad", ["Pool", "Becken"]),
    "popsicle": ("eis_am_stiel", "das Eis am Stiel", []),
    "postcard": ("postkarte", "die Postkarte", ["Postkarten"]),
    "potato": ("kartoffel", "die Kartoffel", ["Kartoffeln"]),
    "power outlet": ("steckdose", "die Steckdose", ["Steckdosen"]),
    "purse": ("handtasche", "die Handtasche", ["Tasche", "Taschen"]),
    "rabbit": ("hase", "der Hase", ["Hasen", "Kaninchen"]),
    "raccoon": ("waschbaer", "der Waschbär", ["Waschbären"]),
    "radio": ("radio", "das Radio", ["Radios"]),
    "rain": ("regen", "der Regen", ["Regenschauer", "Tropfen"]),
    "rainbow": ("regenbogen", "der Regenbogen", []),
    "rake": ("rechen", "der Rechen", ["Harke"]),
    "remote control": ("fernbedienung", "die Fernbedienung", []),
    "rhinoceros": ("nashorn", "das Nashorn", ["Nashörner"]),
    "rifle": ("gewehr", "das Gewehr", ["Gewehre"]),
    "river": ("fluss", "der Fluss", ["Flüsse", "Flüssen", "Flusses", "Bach", "Strom"]),
    "roller coaster": ("achterbahn", "die Achterbahn", []),
    "roller skates": ("rollschuh", "der Rollschuh", ["Rollschuh", "Rollschuhe"]),
    "sailboat": ("segelboot", "das Segelboot", ["Boot", "Boote", "Segelschiff"]),
    "sandwich": ("sandwich", "das Sandwich", ["Pausenbrot"]),
    "saw": ("saege", "die Säge", ["Sägen"]),
    "saxophone": ("saxofon", "das Saxofon", ["Saxophon"]),
    "school bus": ("schulbus", "der Schulbus", []),
    "scissors": ("schere", "die Schere", ["Scheren"]),
    "scorpion": ("skorpion", "der Skorpion", ["Skorpione"]),
    "screwdriver": ("schraubenzieher", "der Schraubenzieher", ["Schraubendreher"]),
    "sea turtle": ("schildkroete", "die Schildkröte", ["Schildkröten"]),
    "shark": ("hai", "der Hai", ["Haie", "Haifisch"]),
    "sheep": ("schaf", "das Schaf", ["Schafe", "Schafen", "Lamm"]),
    "shoe": ("schuh", "der Schuh", ["Schuhe", "Schuhen", "Stiefel"]),
    "shorts": ("kurze_hose", "die kurze Hose", ["Shorts"]),
    "shovel": ("schaufel", "die Schaufel", ["Schaufeln", "Spaten"]),
    "sink": ("waschbecken", "das Waschbecken", ["Spüle"]),
    "skateboard": ("skateboard", "das Skateboard", []),
    "skull": ("schaedel", "der Schädel", ["Totenkopf"]),
    "skyscraper": ("wolkenkratzer", "der Wolkenkratzer", ["Hochhaus", "Hochhäuser"]),
    "sleeping bag": ("schlafsack", "der Schlafsack", []),
    "smiley face": ("laecheln", "das Lächeln", ["Smiley"]),
    "snail": ("schnecke", "die Schnecke", ["Schnecken"]),
    "snake": ("schlange", "die Schlange", ["Schlangen"]),
    "snorkel": ("schnorchel", "der Schnorchel", []),
    "snowflake": ("schneeflocke", "die Schneeflocke", ["Schneeflocken", "Schnee"]),
    "snowman": ("schneemann", "der Schneemann", ["Schneemänner"]),
    "soccer ball": ("fussball", "der Fußball", ["Fußbälle", "Ball", "Bälle"]),
    "sock": ("socke", "die Socke", ["Socken", "Strumpf", "Strümpfe"]),
    "spider": ("spinne", "die Spinne", ["Spinnen"]),
    "spoon": ("loeffel", "der Löffel", ["Löffeln"]),
    "square": ("quadrat", "das Quadrat", ["Quadrate", "Viereck"]),
    "squirrel": ("eichhoernchen", "das Eichhörnchen", []),
    "stairs": ("treppe", "die Treppe", ["Treppen", "Stufe", "Stufen"]),
    "star": ("stern", "der Stern", ["Sterne", "Sternen", "Sterns"]),
    "steak": ("steak", "das Steak", ["Fleisch"]),
    "stethoscope": ("stethoskop", "das Stethoskop", []),
    "stop sign": ("schild", "das Schild", ["Schilder", "Stoppschild"]),
    "strawberry": ("erdbeere", "die Erdbeere", ["Erdbeeren", "Beere", "Beeren"]),
    "streetlight": ("strassenlaterne", "die Straßenlaterne", []),
    "submarine": ("uboot", "das U-Boot", ["U-Boote", "Unterseeboot"]),
    "suitcase": ("koffer", "der Koffer", ["Koffern", "Gepäck"]),
    "sun": ("sonne", "die Sonne", ["Sonnen"]),
    "swan": ("schwan", "der Schwan", ["Schwäne", "Schwänen"]),
    "sweater": ("pullover", "der Pullover", ["Pulli"]),
    "swing set": ("schaukel", "die Schaukel", ["Schaukeln"]),
    "sword": ("schwert", "das Schwert", ["Schwerter", "Schwertern", "Degen"]),
    "syringe": ("spritze", "die Spritze", ["Spritzen"]),
    "t-shirt": ("hemd", "das Hemd", ["Hemden", "T-Shirt", "Shirt"]),
    "table": ("tisch", "der Tisch", ["Tische", "Tischen", "Tisches", "Schreibtisch"]),
    "teapot": ("teekanne", "die Teekanne", ["Kanne", "Kannen"]),
    "teddy-bear": ("teddy", "der Teddy", ["Teddybär"]),
    "telephone": ("telefon", "das Telefon", ["Telefone", "Handy", "Smartphone"]),
    "television": ("fernseher", "der Fernseher", ["Fernsehen"]),
    "tennis racquet": ("tennisschlaeger", "der Tennisschläger", ["Tennis"]),
    "tent": ("zelt", "das Zelt", ["Zelte", "Zelten"]),
    "tiger": ("tiger", "der Tiger", ["Tigern"]),
    "toaster": ("toaster", "der Toaster", []),
    "toilet": ("toilette", "die Toilette", ["Toiletten", "Klo"]),
    "tooth": ("zahn", "der Zahn", ["Zähne", "Zähnen"]),
    "toothbrush": ("zahnbuerste", "die Zahnbürste", ["Zahnbürsten", "Bürste"]),
    "toothpaste": ("zahnpasta", "die Zahnpasta", []),
    "tornado": ("tornado", "der Tornado", []),
    "tractor": ("traktor", "der Traktor", ["Traktoren"]),
    "traffic light": ("ampel", "die Ampel", ["Ampeln"]),
    "train": ("zug", "der Zug", ["Züge", "Zügen", "Eisenbahn", "Bahn", "Lokomotive"]),
    "tree": ("baum", "der Baum", ["Bäume", "Bäumen", "Baumes", "Wald", "Wälder"]),
    "triangle": ("dreieck", "das Dreieck", ["Dreiecke"]),
    "trombone": ("posaune", "die Posaune", []),
    "truck": ("laster", "der Laster", ["LKW"]),
    "trumpet": ("trompete", "die Trompete", ["Trompeten"]),
    "umbrella": ("regenschirm", "der Regenschirm", ["Regenschirme", "Schirm", "Schirme"]),
    "underwear": ("unterwaesche", "die Unterwäsche", ["Unterhose"]),
    "van": ("kleinbus", "der Kleinbus", ["Lieferwagen"]),
    "vase": ("vase", "die Vase", ["Vasen"]),
    "violin": ("geige", "die Geige", ["Geigen", "Violine"]),
    "washing machine": ("waschmaschine", "die Waschmaschine", ["Waschmaschinen"]),
    "watermelon": ("melone", "die Melone", ["Melonen", "Wassermelone"]),
    "whale": ("wal", "der Wal", ["Wale", "Walen", "Walfisch"]),
    "wheel": ("rad", "das Rad", ["Räder", "Rädern", "Reifen"]),
    "windmill": ("windmuehle", "die Windmühle", ["Windmühlen", "Mühle", "Mühlen"]),
    "wine bottle": ("flasche", "die Flasche", ["Flaschen", "Weinflasche"]),
    "wine glass": ("glas", "das Glas", ["Gläser", "Gläsern", "Weinglas"]),
    "wristwatch": ("armbanduhr", "die Armbanduhr", []),
    "zebra": ("zebra", "das Zebra", ["Zebras"]),
    "zigzag": ("zickzack", "das Zickzack", []),
}


def normalize_key(raw: str) -> str:
    s = re.sub(r"^(?:der|die|das|ein|eine)\s+", "", str(raw).strip(), flags=re.I)
    s = re.sub(r"[^a-zA-ZäöüÄÖÜß0-9_-]", "", s).lower()
    return (
        s.replace("ä", "ae")
        .replace("ö", "oe")
        .replace("ü", "ue")
        .replace("ß", "ss")
    )


def stroke_point_count(drawing) -> int:
    return sum(len(stroke[0]) for stroke in drawing)


def pick_best_drawing(lines):
    candidates = []
    for line in lines:
        line = line.strip()
        if not line or not line.endswith("}"):
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not item.get("recognized"):
            continue
        drawing = item.get("drawing")
        if not drawing or not (2 <= len(drawing) <= 16):
            continue
        pts = stroke_point_count(drawing)
        if not (10 <= pts <= 110):
            continue
        # Prefer medium complexity: ~4-9 strokes, ~25-65 points (clear & fast to animate)
        score = abs(len(drawing) - 6) * 4 + abs(pts - 42) * 0.4
        candidates.append((score, drawing))
    if not candidates:
        return None
    candidates.sort(key=lambda x: x[0])
    return candidates[0][1]


def drawing_to_paths(drawing, width=120.0, height=100.0, pad=12.0):
    xs = [x for stroke in drawing for x in stroke[0]]
    ys = [y for stroke in drawing for y in stroke[1]]
    if not xs or not ys:
        return []
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    span_x = max(1.0, max_x - min_x)
    span_y = max(1.0, max_y - min_y)
    scale = min((width - 2 * pad) / span_x, (height - 2 * pad) / span_y)
    off_x = (width - span_x * scale) / 2.0 - min_x * scale
    off_y = (height - span_y * scale) / 2.0 - min_y * scale

    paths = []
    for stroke in drawing:
        sx, sy = stroke[0], stroke[1]
        if not sx:
            continue
        pts = []
        for x, y in zip(sx, sy):
            nx = round(x * scale + off_x, 1)
            ny = round(y * scale + off_y, 1)
            # Drop consecutive identical points
            if pts and math.hypot(nx - pts[-1][0], ny - pts[-1][1]) < 0.8:
                continue
            pts.append((nx, ny))
        if not pts:
            continue
        if len(pts) == 1:
            x0, y0 = pts[0]
            paths.append(f"M {x0:g} {y0:g} L {round(x0 + 0.8, 1):g} {y0:g}")
        else:
            segs = [f"M {pts[0][0]:g} {pts[0][1]:g}"]
            for x1, y1 in pts[1:]:
                segs.append(f"L {x1:g} {y1:g}")
            paths.append(" ".join(segs))
    return paths


def fetch_category(category: str):
    url = BASE_URL + quote(category) + ".ndjson"
    req = Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Range": f"bytes=0-{RANGE_BYTES - 1}",
        },
    )
    with urlopen(req, timeout=20) as resp:
        raw = resp.read().decode("utf-8", errors="ignore")
    lines = raw.splitlines()
    # Last line may be truncated by the Range header; ignore it
    if len(lines) > 1:
        lines = lines[:-1]
    drawing = pick_best_drawing(lines)
    if not drawing:
        return category, None
    return category, drawing_to_paths(drawing)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        default=str(Path(__file__).resolve().parents[1] / "public" / "word-sketches.json"),
    )
    parser.add_argument("--workers", type=int, default=12)
    args = parser.parse_args()

    sketches = {}
    aliases = {}
    failed = []

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(fetch_category, cat): cat for cat in CATEGORIES}
        for fut in as_completed(futures):
            cat = futures[fut]
            key, label, cat_aliases = CATEGORIES[cat]
            try:
                _, paths = fut.result()
            except (HTTPError, URLError, TimeoutError, OSError) as exc:
                failed.append((cat, str(exc)))
                continue
            if not paths:
                failed.append((cat, "no recognized drawing in sample"))
                continue
            norm_key = normalize_key(key)
            sketches[norm_key] = {
                "label": label,
                "kind": "object",
                "strokes": paths,
            }
            for alias in cat_aliases:
                na = normalize_key(alias)
                if na and na != norm_key and na not in sketches:
                    aliases[na] = norm_key

    # Ensure no alias shadows a direct sketch key
    for k in list(aliases.keys()):
        if k in sketches:
            del aliases[k]

    payload = {
        "version": 1,
        "source": "Google Quick, Draw! (CC BY 4.0)",
        "licenseURL": "https://creativecommons.org/licenses/by/4.0/",
        "viewBox": "0 0 120 100",
        "sketches": dict(sorted(sketches.items())),
        "aliases": dict(sorted(aliases.items())),
    }

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # Also write a copy next to index.html so root static hosting serves /word-sketches.json
    root_copy = Path(__file__).resolve().parents[1] / "word-sketches.json"
    if out_path.resolve() != root_copy.resolve():
        root_copy.write_text(out_path.read_text(encoding="utf-8"), encoding="utf-8")

    size_kb = out_path.stat().st_size / 1024.0
    print(
        f"Built {len(sketches)} sketches + {len(aliases)} aliases "
        f"({len(sketches) + len(aliases)} German forms) -> {out_path} ({size_kb:.1f} KB)"
    )
    if failed:
        print(f"Skipped {len(failed)} categories: {failed[:8]}", file=sys.stderr)


if __name__ == "__main__":
    main()
