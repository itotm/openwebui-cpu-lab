# Lettering: images with exact words

Image models misspell words, above all the small ones. The 🔤 Lettering tool
([scritte_sdcpp.py](../shared/comune/strumenti/immagini_sdcpp.py), version 1.9.12) splits the work: one model draws the scene without
words, another finds the parts, a third draws the title, and the program typesets all the other words with real fonts. It
makes labelled projects (machines, inventions, diagrams), titles, captions and signs.

[← back to server1](README.md) · [architecture](architecture.md) · [test results](tests/README.md#lettering)

## How to ask

Auto tools switches Lettering on when the message asks for words in an image ("a sticker to advertise…" alone switches on
Images only); the 🔤 Lettering switch in the *+* menu
does it by hand.

| Request | Result |
| --- | --- |
| "Draw the project of a lentil-squeezing machine, with its parts and explanations" | a project with labels; a window asks for the style first |
| "… in steampunk style", "… as a comic" | the same project in another of the 32 styles, or in one of the 554 styles of the Image menu |
| "… and invent a style" | a new style, made up by Gemma 4 E4B, without the window |
| "… as a draft", "in bozza" | a quick version to try an idea ([drafts](#drafts)) |
| "… with a detail of the lever" | the part also drawn enlarged in a circle; otherwise it happens once in five, and "without details" prevents it |
| "… with a simple title" | the title typeset with a font instead of drawn |
| "… with the title at the bottom right" (top, left…) | the title there, with a scene composed to leave it room |
| "The project of a machine that irons socks" | the large title is a name invented for the machine; a name given by the user is kept |
| "… invented by prof. Ada Bianchi" | the inventor in the subtitle and drawn inside the scene; never invented when the message names nobody |
| "… in an ironic tone", "for children", "no jokes" | names, explanations and notes in that tone; without a request they are plain and factual |
| "… with a warning" | the note in a box; otherwise it appears once in ten, and "without the box" prevents it |
| "Add labels to this image" | labels on the latest image of the chat |
| "A bakery with the sign *Da Gino*" | a scene with one piece of text |
| "Write *Happy birthday* at the top", after an image | the words laid over the latest image of the chat, which stays as it is |

The user valve `progetto` sets the usual project style: with a fixed style, or with "✨ Custom · a new description every
time", the window does not appear. With `progetto` on automatic, a style chosen in the general valve `stile` counts for the
projects too. The valve `impaginazione` chooses between the free layout (`libera`, the default) and the
fixed one with side margins (`margini`).

## Use cases

```mermaid
flowchart LR
    U(("User"))
    subgraph L["Lettering"]
        direction TB
        P(["Create a project<br/>with labels and arrows"])
        E(["Label an image<br/>of the chat"])
        T(["Create an image with<br/>a title, caption or sign"])
        S(["Write on an image<br/>of the chat"])
        O(["Choose the style"])
        Q(["Ask for a simple title"])
        R(["Find the parts"])
        D(["Draw the title"])
        W(["Add the words"])
        V(["Read the words back"])
    end
    F(("FLUX.3"))
    X(("Qwen3-VL"))
    I(("Ideogram"))
    M(("MOSS-Image"))
    G(("Gemma 4<br/>E4B"))
    U --- P
    U --- E
    U --- T
    U --- S
    O -. "extends" .-> P
    O -. "extends" .-> E
    Q -. "extends" .-> D
    P -. "includes" .-> R
    E -. "includes" .-> R
    P -. "includes" .-> D
    E -. "includes" .-> D
    T -. "includes" .-> W
    S -. "includes" .-> W
    D -. "includes" .-> V
    W -. "includes" .-> V
    P --- F
    T --- F
    W --- F
    W --- I
    W --- M
    D --- M
    R --- X
    V --- G
    style L fill:#fafafa,stroke:#999999
```

"Includes" marks a step that is part of the use case, "extends" something added only when the user asks for it.

## Workflow

```mermaid
flowchart TD
    subgraph F1["1 · Request"]
        A["The user writes in the chat"] --> B["Auto tools switches Lettering on"]
        B --> C["The chat model prepares title, labels,<br/>note and the scene in English"]
    end
    subgraph F2["2 · Check"]
        K{"Is the call<br/>right?"}
        K -- "yes" --> ST["Choose style and model:<br/>if none is named, a window asks"]
    end
    C --> K
    K -- "no: write it again" --> C
    subgraph F3["3 · Scene"]
        NO["For a project, Gemma 4 E4B writes<br/>captions, sections and side notes"] --> SC["FLUX.3 draws the scene without words,<br/>or the chat image is taken"]
    end
    ST --> NO
    SC --> TP{"Are there<br/>labels?"}
    subgraph F4["4a · Project"]
        PA["Qwen3-VL finds the parts"] --> TI["MOSS-Image draws the title"]
        TI --> R1["Qwen3-VL reads it back: if wrong,<br/>it is drawn once more and the better one is used"]
        R1 --> CO["The program places title, labels, arrows<br/>and notes on the empty paper"]
    end
    subgraph F5["4b · Title or sign"]
        SW["MOSS-Image draws the words apart;<br/>on signs Ideogram adds them"] --> R2["Qwen3-VL reads them back:<br/>if wrong, once more, then a font"]
    end
    TP -- "yes" --> PA
    TP -- "no" --> SW
    subgraph F6["5 · Delivery"]
        OK["Image in the chat,<br/>times and a one-sentence answer"]
    end
    CO --> OK
    R2 --> OK
    classDef model fill:#e3f0fb,stroke:#3b7ab5,color:#1b2b3a
    classDef program fill:#eaf6e6,stroke:#5a9a48,color:#1b2b3a
    class C,B,SC,NO,PA,TI,R1,SW,R2 model
    class ST,CO,OK program
    classDef phase fill:#fafafa,stroke:#999999
    class F1,F2,F3,F4,F5,F6 phase
```

Blue steps are done by models, green ones by the program. The chat model calls one function, `image_with_text`: with the
`labels` field filled in it takes the project route, otherwise the title and sign route.

## Who does what

| Task | Model | Valve |
| --- | --- | --- |
| Invents names and explanations, describes the scene in English | the chat model | – |
| Draws the scene, without words | FLUX.3 klein | `modello_progetti` (projects); Image menu (titles and signs) |
| Finds the parts in the drawing | Qwen3-VL 4B | `modello_vista` |
| Draws title and subtitle of the projects | MOSS-Image | `modello_titolo` |
| Invents a style and the idea of a title | Gemma 4 E4B | `modello_scelta`, else `modello_verifica` |
| Writes captions, section names and side notes of a project | Gemma 4 E4B | `modello_scelta` |
| Draws a title or caption to lay over a scene | MOSS-Image | `modello_titolo` |
| Chooses the look of those words from the scene | Qwen3-VL 4B | `modello_verifica` |
| Adds words on an object of the scene (sign, label) | Ideogram 4.6, then FLUX.3 klein | `modelli_scritte` |
| Reads the drawn words back | Qwen3-VL 4B | `modello_verifica` |
| Writes labels, explanations, note and arrows | none: the program (Pillow), with real fonts | – |

## Project route

### 1. Checking the call

The chat model can be small, so the tool repairs the call. What it cannot repair goes back to the chat model **once per
message, with everything that is wrong in one answer**. Up to version 1.8.0 each fault went back on its own: after the second
one Gemma 4 26B wrote the call as text in the chat, and after 10 minutes there was no drawing.

Repaired by the tool:

- **All the parameters ended up inside `labels`**: they are put back in place.
- **Shortened titles of people** ("prof. dott. ing. arch."): restored as the user wrote them.
- **Labels all on one line**: split again into groups of three fields.
- **Subtitle**: it is the inventor, and stays only if the user wrote those words.
- **Short and complete labels mixed on one line**, separated by commas, or with `_` in the part: read all the same.
- **Two labels for the same part** ("spinning cat" and "rotating cat") or with the same name: one is kept, the one with an
  explanation.
- **No name for the machine**: with an empty title, "Project of…" or only the inventor, Gemma 4 E4B invents it in a few seconds.
  Any other name written by the chat model stays, even when it only repeats the object.
- **Parts that the scene does not mention**: accepted, because the drawing prompt lists every part anyway.

Sent back, once:

- **Scene not in English.**
- **Labels in the wrong form** (below). The second time the tool goes on with what it has.

Up to version 1.9.3 a missing name, a repeated label and parts missing from the scene went back too. A second call costs one to
four minutes ([test](tests/README.md#lettering)), so now only what the tool cannot repair goes back.

Labels are in the wrong form when:

1. fewer than 2 lines are usable;
2. the parts are not in English;
3. fewer than 40 % of the lines have an explanation (short labels, `part | name |`, are fine up to there);
4. more than half of the names are longer than 7 words.

### 2. Style and model

The style comes from the first of these that is present:

1. the user valve `progetto`, or on automatic the general valve `stile`; if the message names another style, the status line
   says that the valve counts;
2. the last message of the user ("invent a style", "surprise me" = a new one);
3. the style passed by the chat model, if the user wrote it in an earlier message;
4. the style used before in the same chat, if the message asks for a change ("again", "bigger", "correct", "add");
5. the window.

**The window** lists the 32 styles and **✨ Custom**; a style already used in the chat comes first.

- **✨ Custom** writes a new description. Picked from the list, Gemma 4 E4B makes it up from two techniques drawn at random
  from a list of 44 (stained glass, linocut, embroidery, mosaic…), never the latest ones. With words in the *Other* field,
  the description follows them.
- E4B gives the name, the look, the lettering of the title and the closest of the 32 styles: arrows, box and paper
  come from that one. The description must be in English, 12 to 80 words; after two failed attempts the colour technical
  plate is used. The status line shows name and description.
- The latest 20 invented styles can be asked for by name until Open WebUI restarts.
- **Cancel** = no drawing. The window stays open for up to 30 minutes while the page is open; after that, or with a call
  without a browser (API) = colour technical plate.
- When an image style of the menu draws the scene, or an image of the chat is labelled, the window does not appear.

The blueprint is used only when it is written in the message, picked or set as the usual style. Negations count: "not
a blueprint" does not select it. A model picked in the Image menu or named in the message wins over FLUX.3; if it is an
image style, the drawing follows that style.

### 3. Fonts and title by tags

Fonts and title follow the style and change every time. The data are in
[lettering.json](../shared/comune/catalogo/lettering.json), which the tool reads again by itself when it changes:

| Table | Content |
| --- | --- |
| `tag` | 44 tags in four groups: period, world (comics, manga, East…), technique, tone; each group has a weight, period the heaviest |
| `caratteri` | the 65 fonts: 4–5 tags, what each is good for (title, labels, small text), the words that ask for it, a size correction |
| `stili` | the 554 styles of the Image menu, 3–5 tags each; the 32 project styles have theirs in the tool source |
| `titoli` | 52 ways of drawing a title: tags, letters, ornaments |
| `forme` | 14 shapes of the letters (tall and narrow, arched upwards…), and the tags they go with |

```mermaid
flowchart LR
    A["Tags of the style"] --> B["Fonts and ways of drawing the title<br/>with the most tags in common"]
    B --> C["A few are drawn at random"]
    C --> D["Gemma 4 E4B picks three fonts<br/>and invents letters and ornament"]
    D --> E["Fonts for the program,<br/>description for MOSS-Image"]
```

- The program narrows the choice, the helper decides: shown every font, E4B always picks the most typical one, so it sees
  four per role. It takes about 13 s. If it does not answer, the choice is random among the same candidates.
- The chat model has no part in it; a font asked for in the message still wins.
- Before, the 12 styles had three fixed fonts each, and every style of the Image menu got those of the technical plate.
- To change a font or a tag: edit the file, then run
  [lettering_controlla.py](../shared/comune/catalogo/lettering_controlla.py), which checks it, measures new fonts and
  publishes it. No restart.

### 4. Scene and notes

**How many labels.** Chat models always write eight if left alone. A note at the end of the user message gives a number drawn
at random, from 2 to 20 (median 6.8); beyond 4–5 some are short, a name without explanation. A number written by the user is
kept (up to 20), "many descriptions" gives 10 to 14, "detailed" at least 8. The note comes from the 🔤 switch or from Auto
tools; it goes at the end of the message, so the prompt cache is kept. The labels are those of the call: Qwen3-VL looks only
for them in the drawing and adds none.

**What the valves have already decided.** Auto tools writes it in the same note, one parameter at a time, so the chat model
leaves those fields empty ([shared](../shared/README.md#rules-of-the-tools)).

**Composition.** One of 8 compositions, never the same twice in a row, says where the subject stands and where the paper
stays empty; a place for the title given in the chat picks one that leaves room there. Once in five, or when the message
asks for it, the scene gets a magnified detail of a part. Only if the user names an inventor, that person appears inside the
scene, busy with the machine; a medallion portrait only on request.

**Notes.** Before the scene, one short call to Gemma 4 E4B writes the captions of the extra drawings, up to three section
names and two or three side notes. It runs alone: beside another model, on a CPU, both slow down. The tool decides the
language from the labels and shows E4B a sample of them, because the scene and the extra drawings are described in English and
E4B tends to follow them ([test](tests/README.md#lettering)). Notes that come back in English for labels in another language
are dropped; without an answer the plate has no sections and no side notes.

**Drawing.** The prompt is the description of the style, the composition, the subject, the list of the parts to show
clearly and a ban on words. First the tool removes what spoils the result: other styles, the kind of paper, "labeled
parts". With those, FLUX draws misspelt words. "Album cover", "movie poster" and the like become
"illustration", or an unreadable word would appear under the real title.

### 5. Finding the parts

Qwen3-VL 4B gets the drawing and the list, and answers with a box per part or "not there". The arrow points to the centre
of the box; if that is empty paper, it moves to the nearest stroke. A part that is not found keeps its label **without an
arrow**, and the status line says so. If two parts fall on the same point, the first one counts. The same call finds the extra
drawings, for their captions.

### 6. Title

```mermaid
flowchart TD
    A{"Simple title<br/>asked for?"} -- "yes" --> Z["Title typeset with<br/>the font of the style"]
    A -- "no" --> B["Pick the manner: an idea of E4B,<br/>letters made of objects, decoration<br/>of the style"]
    B --> C["MOSS-Image draws only title<br/>and subtitle on a plain background"]
    C --> D["Qwen3-VL 4B reads it back"]
    D --> E{"Right words?"}
    E -- "yes" --> F["The background is removed and<br/>the title goes on the plate"]
    E -- "no, first time" --> C
    E -- "no, second time" --> M["The version read better is used;<br/>if equal, E4B picks by looking"]
    M --> F
    D -- "neither drawing<br/>is usable" --> Z
```

- Size 1280×320, or 1280×400 on two lines when the title is longer than 34 characters.
- The title must be read back exactly; for the small line with the inventor 85 % of the letters is enough, because the reader
  gets such small print wrong even when it is right.
- It is drawn again only once. If both are wrong, the better one is used and the status line says "to be checked". The font
  is used only when neither drawing is usable, for example when the background is not plain.
- The three manners are an idea of E4B, letters built from parts of the project (only in funny or childish styles), and the
  letters and ornament chosen by tags; the same one is never used twice in a row.
- The check is not perfect. Qwen3-VL 4B does it since it judged 42 of 48 drawn titles correctly against 32 for Gemma 4 E4B.
- With the valve `modello_titolo` empty the title is always typeset.

### 7. Layout

With the free layout nothing has a fixed place:

1. the program maps the empty paper of the scene;
2. the title goes near the place of the composition, or where the user asked, as large as fits, on one to three lines: at least
   42 % of the width or 20 % of the height, else the plate grows to make room;
3. each label has about thirty possible places near its part; the combination with short arrows that do not cross each other or
   any words wins. Arrows curve or bend according to the style;
4. sections go beside their labels, the note and the side notes where paper is left, slightly tilted;
5. if something does not fit, the plate grows only on the side that needs it.

It takes less than half a second and no model. When the scene has no empty paper (a photo, a picture of the chat that fills the
frame), or with the valve `impaginazione` = `margini`, the fixed layout is used: margins as wide as 37.5 % of the scene
(`margine_didascalie`) on both sides, each label left or right according to its part, title above, note in the largest free
area.

Arrows, box and paper are those of the style, or of the closest project style when an image style of the menu draws the
scene; the label colours are then taken from the scene. The plate continues in the most
common colour of the edge of the scene, not in the average one, which on light paper with grass and trees gave a brown band.
**The words must always be readable**: on a middle tone neither black nor white stands out, so the paper becomes the most
common light colour of the scene (snow, sky, parchment) or the same colour made lighter; it stays dark only when the
whole scene is dark.
When an image style of the menu draws the scene, there is no grid. Everything is drawn at twice the size and then reduced, for
clean edges.

### Who talks to whom

```mermaid
sequenceDiagram
    actor U as User
    participant C as Chat model
    participant L as Lettering
    participant F as FLUX.3 klein
    participant V as Qwen3-VL 4B
    participant M as MOSS-Image
    participant G as Gemma 4 E4B
    U->>C: Draw the project of…
    C->>L: title, scene, labels, note
    opt labels in the wrong form, once
        L-->>C: what is wrong
        C->>L: corrected call
    end
    opt no style named
        L->>U: which style?
        U-->>L: one of the 32, or Custom
    end
    L->>G: captions, sections, side notes
    G-->>L: in the language of the labels
    L->>F: scene without words
    F-->>L: drawing
    L->>V: drawing and list of the parts
    V-->>L: one box per part
    opt unless a simple title is asked for
        L->>M: title and subtitle, plain background
        M-->>L: drawn title
        L->>V: what does it say?
        G-->>L: the words it reads
        opt wrong words, once
            L->>M: the same title, again
            M-->>L: second title, read back as well
        end
    end
    L->>L: composes the plate
    L-->>U: image in the chat
    L-->>C: done, answer with one sentence
    C-->>U: one sentence
```

## Title and sign route

```mermaid
flowchart TD
    A["Call without labels"] --> B{"Is there a scene<br/>to draw?"}
    B -- "yes" --> C["The chosen model draws the scene<br/>with an empty area"]
    B -- "no" --> D["The chat image<br/>is taken"]
    C --> E{"Over 80 characters,<br/>or a font asked for?"}
    D --> E
    E -- "yes" --> K["Words typeset with a real font"]
    E -- "no" --> P{"Where do they go?"}
    P -- "top, bottom, centre, side" --> S1["Gemma 4 E4B looks at the scene<br/>and describes the letters"]
    S1 --> S2["MOSS-Image draws only the words,<br/>on a plain background"]
    S2 --> S3["Qwen3-VL 4B reads them back"]
    S3 -- "wrong, first attempt" --> S2
    S3 -- "wrong, second attempt" --> K
    S3 -- "right" --> S4["The background is removed and the words<br/>are laid where there is room"]
    P -- "on an object of the scene" --> F["Ideogram adds the words;<br/>FLUX.3 at the second attempt"]
    F --> G["Only the changed area is kept:<br/>the rest is the original scene"]
    G --> H["Qwen3-VL 4B reads them back"]
    H -- "wrong, first attempt" --> F
    H -- "wrong, second attempt" --> K
    H -- "right" --> M["Save and show the image"]
    S4 --> M
    K --> M
```

**Words laid over the scene** (top, also when no place is given, bottom, centre, left, right):

- No model draws the scene again: the words are made apart and laid over it.
- The program looks for the largest empty area in the place asked for. If there is none at the top or at the bottom and the
  edge is nearly plain, it extends the image on that side and trims background on the opposite one. A light or dark outline is
  added only when the letters would be hard to read.
- With a new scene two images are saved, first the one without words (`senza-scritte.png`), then the finished one.
- When the chat model does not pass the place, the message of the user decides ("write CIAO below").

**No words that nobody asked for.** If Lettering is still on from an earlier message and the chat model passes words that the
user neither wrote nor asked for, the tool refuses and points to `generate_image`. With the 🔤 switch on by hand the check is
off.

**Reading back**

- The check compares letters, accents and digits; case, spaces and punctuation do not count.
- The model is not told which text to expect: it gets the image and writes what it reads.
- If the check cannot run, the words are kept and the status line says they were not verified.
- The font is chosen from the words of the `lettering` field ("neon", "handwritten", "gothic") and from the tags of the style
  ([fonts](software.md#fonts-of-the-lettering-tool)).
- "Simple title" leads to the font here too.

## Drafts

"As a draft" or "in bozza" in the message, or the size *draft* in the valves, makes a quick version, in Lettering and
Images alike. It is for trying a style, a subject or the tool itself: the final version is a new drawing, not the same one
enlarged.

- **FLUX.3 klein and Fibo 2.0** give a picture of the full size: the model draws it with half the sides, sd-server enlarges it with Lanczos
  (`hires`) and a single step at full size (`custom_sigmas` 0.25, 0) cleans it up. FLUX.3 takes 67 s instead of 160, Fibo 92 instead of 157
  ([test](tests/README.md#q5_1-files-and-the-full-size-draft)). Only for new pictures of at least 0.5 megapixels; the models are in the valve
  `modelli_veloci`.
- **The other models** draw the area of a 256×256 square, in the proportions asked for, with half the steps (at least 4). Some need
  more, found by trying every entry of the menu: 384 for Anima; 512 for MiniMax-H3, SDXL and SD 1.5, the last two with all their steps;
  768 for Iris. Below that they repeat the subject or do not compose the scene.
- The title is drawn at half its size and is not read back, so it may contain a mistake.
- Labels, fonts and layout are those of the final version.
- A project takes about 2 min 30 s.

## The 32 project styles

| Style | Name in the tool | Selected by (Italian or English) | Arrows |
| --- | --- | --- | --- |
| **Colour technical plate** (first in the window) | Tavola tecnica a colori | tavola tecnica | thin, technical |
| Blueprint | Blueprint | blueprint, cianografia, cyanotype | thin, technical |
| Inventor's notebook | Taccuino dell'inventore | taccuino, stile Leonardo, rinascimento | pen |
| Nineteenth-century patent | Brevetto dell'Ottocento | brevetto, patent, Ottocento | thin, technical |
| Steampunk | Steampunk | steampunk, vittoriano, victorian | brass |
| Comic contraption | Macchina strampalata a fumetti | fumetto, cartoon, comic | marker |
| Encyclopedia cutaway | Spaccato da enciclopedia | spaccato, cutaway, enciclopedia | elbow |
| 1950s appliance | Elettrodomestico anni '50 | anni 50, fifties, 1950 | ribbon |
| Modern isometric | Isometrico moderno | isometrico, isometric, infographic | elbow |
| Designer's sketch | Schizzo da designer | schizzo, da designer, concept art | marker |
| Hologram of the future | Ologramma del futuro | ologramma, hologram, futuristic, sci-fi | neon |
| Natural history plate | Tavola da museo naturale | botanica, museo naturale, natural history | ornate |
| Flemish village | Villaggio fiammingo | villaggio fiammingo | pen |
| Illuminated manuscript | Codice miniato | codice miniato, amanuense | ornate |
| Heavy metal | Heavy metal | heavy metal, stile metal | elbow |
| Art Deco poster | Manifesto Art Déco | art déco, anni 20 | elbow |
| Constructivist poster | Manifesto costruttivista | costruttivista, constructivist | elbow |
| Circus poster | Manifesto da circo | manifesto da circo, vecchio west | ribbon |
| School blackboard | Lavagna di scuola | stile lavagna, gessetti, chalkboard | chalk |
| 8-bit videogame | Videogioco a 8 bit | 8 bit, pixel art | elbow |
| Clay model | Modellino di plastilina | in plastilina, claymation | marker |
| Assembly sheet | Foglio di montaggio | istruzioni di montaggio | thin, technical |
| Psychedelic 1970s | Psichedelico anni '70 | anni 70, psichedelico, seventies | ribbon |
| Cubist painting | Dipinto cubista | cubista, cubism | elbow |
| 1980s synthwave | Synthwave anni '80 | synthwave, outrun, vaporwave | neon |
| Linocut | Linoleografia | linoleografia, linocut | marker |
| Technical ink drawing | Disegno tecnico a china | disegno tecnico, technical drawing | thin, technical |
| Children's picture book | Libro illustrato per bambini | libro illustrato, storybook | pen |
| Neon cyberpunk | Cyberpunk al neon | cyberpunk | neon |
| Ink sketch | Schizzo a china | schizzo a china, ink sketch | pen |
| Greek vase | Vaso greco | stile vaso greco, figure nere | pen |
| Ice sculpture | Scultura di ghiaccio | scultura di ghiaccio, ice sculpture | thin, technical |

A style of the Image menu named in the message ("in the style of Bruegel") works for a project too: the scene follows it, and
fonts, title and arrows are chosen by its tags.

Scene, tags, colours and trigger words of each style are in `_PROGETTI`, in the tool source; its fallback letters and
decorations in `_TITOLI`, the grey line of the window in `_USI_PROGETTO`. A new style needs an entry in all three.

## Parameters and valves

Parameters of `image_with_text`, written by the chat model:

| Parameter | Content |
| --- | --- |
| `text` | title, or "title \| subtitle"; in a project the name of the machine and its inventor |
| `prompt` | the scene in English, without words; empty = use the chat image |
| `labels` | 2–20 lines "part in English \| name \| explanation", the explanation empty in the short ones |
| `note` | box "heading \| text" |
| `simple_title` | `yes` only if the user asks for a simple title |
| `placement`, `lettering` | where the words go and how they look (titles and signs) |
| `method` | `font` or `ai`, only if asked for |
| `image_url`, `size`, `style`, `model` | starting image, format (or `draft`), style and model, only if asked for |

Main valves:

| Valve | Value | Effect |
| --- | --- | --- |
| `modello_progetti` | FLUX.3 klein | draws the scene of the projects |
| `impaginazione` | libera | layout of the projects: `libera` = different every time, `margini` = scene in the middle, labels at the sides |
| `modello_titolo` | MOSS-Image | draws the title of the projects and the words laid over a scene; with two names separated by a comma the second one does the second attempt; empty = always the font |
| `modello_scelta` | gemma-4-e4b | picks the fonts, invents the letters of the title, writes captions and side notes |
| `caratteri` | empty | exceptions to the fonts of `lettering.json`: `words=file.ttf[:weight]` |
| `modello_vista` | qwen3-vl-4b | finds the parts |
| `modello_verifica` | qwen3-vl-4b | reads the words back; empty = no check |
| `modelli_scritte` | Ideogram 4.6, FLUX.3 klein | add the words on objects of the scene, in order of attempt |
| `tentativi_scritta` | 2 | attempts before the font |
| `max_caratteri_scritta` | 80 | longer texts go straight to the font |
| `margine_didascalie` | 0.375 | width of each margin, relative to the scene (`margini` layout) |
| `soglia_ricucitura` | 24 | how much a pixel must change to be taken from the edit |

## Times

A project with 5 labels in an invented style, scene at 880×672, whose title had to be drawn twice:

| Step | Time |
| --- | --- |
| Invented style (Gemma 4 E4B) | 22 s |
| Scene (FLUX.3 klein) | 4 min 9 s |
| Finding 5 parts (Qwen3-VL 4B) | 38 s |
| Title (MOSS-Image), first drawing with model loading | 2 min 6 s |
| Title, second drawing | 1 min 56 s |
| Reading each title back (then with Gemma 4 E4B; about 11 s with Qwen3-VL 4B) | 6–7 s |
| **Total** | **9 min 36 s** |

With a title that is right the first time it takes about 2 minutes less; with a simple title about 4.

The chat model needs its own time to write the call: 98 s with Gemma 4 26B for 8 labels.

## Changing and installing the tool

```mermaid
flowchart LR
    S["One common source"] --> B["strumenti_immagini.py"]
    B --> I["Images"]
    B --> R["Retouch"]
    B --> L["Lettering"]
    I --> O["strumenti.py<br/>installs in Open WebUI"]
    R --> O
    L --> O
```

Images, Retouch and Lettering come from
[one source](../shared/comune/strumenti/immagini_sdcpp.py): change that file, never
`scritte_sdcpp.py`. Build with [strumenti_immagini.py](../shared/comune/strumenti/strumenti_immagini.py), then install with
[strumenti.py](../shared/comune/owui/strumenti.py) and [funzioni.py](../shared/comune/owui/funzioni.py), as in
[setup.md](setup.md). llama-swap does not need a reload.

## Troubleshooting

| Symptom | Likely cause | What to do |
| --- | --- | --- |
| Lettering does not start | Auto tools did not choose it, or the message does not speak of words | switch on 🔤 Lettering in the *+* menu |
| A label has no arrow | the part is not in the drawing, or was not recognised | make the image again, or ask for simpler, common parts |
| Misspelt words inside the scene | FLUX wrote in spite of the ban | make the image again |
| The title is in a plain font | a simple title was asked for, or neither drawing was usable | the status line gives the reason |
| A wrong letter in the title | the check missed it, or both drawings were wrong ("to be checked") | make the image again, or ask for a simple title |
| Language mistakes in the labels | the chat model writes them | say which one to correct, or use a larger chat model |

## Limits

- Labels are as good as the imagination and the language of the chat model.
- Images with a lot of text (flyers, menus, programmes) are typeset with a font beyond 80 characters: exact, but plain.
