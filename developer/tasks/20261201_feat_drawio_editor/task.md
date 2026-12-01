# draw.io diagram editor for multiline node fields

Status: ready for implementation.

## WHAT

Multiline fields have a diagram editor. The editor opens the draw.io editor
in a modal. The user creates a new diagram or edits an existing one. On
save, the diagram is stored as an image file of the project, and the field
holds the markup that shows the image.

The diagram editor is a block widget of the field widgets, like the table
editor (see [Field widgets](../20261112_feat-field-widgets/task.md)):

| Caret position | Field button | Click |
|---|---|---|
| In the image reference of a diagram | Edit diagram (pencil icon), next to the first line of the reference | Opens the diagram in the draw.io editor. |
| In the reference of an ordinary image | Draw on image (image with a pencil), next to the first line of the reference | Opens a new diagram with the image, see Ordinary images. |
| On a blank line | Insert (`+`), Diagram item of the insert menu | Opens the draw.io editor with an empty diagram. |

The image reference is the markup that shows the image:

- RST: `.. image:: <path>` with its option lines, such as `:alt:`
- Markdown: `![<alt>](<path>)` on its own line.

Save in the draw.io editor:

- writes the diagram files (see File format)
- for a new diagram, inserts the image reference as a block
- for an existing diagram, overwrites its files in place and keeps the
  reference. A diagram outside the folder of the node, for example a
  shared `_assets/architecture.drawio.svg`, is overwritten in place too.
  Every node that shows the diagram shows the new version.
- closes the modal.

Exit in the draw.io editor or Close in the modal header closes the modal.
The field and the files stay as they were. Escape does not close the
modal, so a key press cannot lose a drawing.

The widget works in fields with RST or Markdown markup, the same as the
other field widgets. Fields with HTML markup have no diagram widget.

The widget works in server mode only. The static HTML export shows the
diagram as an ordinary image. draw.io is not needed to view the documents.

### File name

The modal has a header above the draw.io editor.

For a new diagram, the header has a name input. The input already holds a
free name, such as `diagram-1` or `diagram-2`, and the user can change it.
The editor adds `.drawio.svg` and `.drawio.png` to the name. The server
replaces spaces with underscores, the same as for uploaded images.

A new diagram never overwrites a file. If the folder of the node already
has a diagram with this name, the save fails, and the modal shows the
error under the name input. The modal stays open, and the drawing is not
lost. The user changes the name and saves again.

For an existing diagram, the header shows the file name as text. The
editor does not rename diagrams.

### File format

A diagram file is an image with the draw.io diagram embedded in it. The
browser shows the file as an image, and draw.io opens the same file as an
editable diagram.

The editor saves a diagram as two files with one name. Both files hold
the diagram data, so each file can be opened and edited in draw.io:

- `<name>.drawio.svg`: the main file
- `<name>.drawio.png`: a copy for outputs that cannot show SVG, such as
  LaTeX.

On every save, the editor writes both files, whichever file it opened.
When both files exist, the editor opens the SVG.

The reference in the field:

- RST: `.. image:: <path>/<name>.drawio.*`. The StrictDoc HTML takes the
  SVG, because SVG comes first in the list of supported formats. Sphinx
  takes the SVG for HTML and the PNG for LaTeX (SDOC-LLR-216).
- Markdown: `![](<path>/<name>.drawio.svg)`. Markdown has no wildcard.

An existing diagram can have only one of the two files, for example a
`.drawio.png` from an older project or a `.drawio.svg` made in another
tool. The editor opens the file that exists. On save, the editor writes
this file and adds the missing file next to it. The reference in the field
stays as it was.

### Image references

The widget finds the image references in the field text. A reference is a
diagram if its path ends with `.drawio.svg`, `.drawio.png`, or
`.drawio.*`. Any other reference to an image of a supported format in the
project is an ordinary image. An image from another site, such as
`https://...`, and an RST wildcard of an ordinary image get no button. The
widget does not read the image files to decide, so it recognizes the
references in the field text at once, the same way the table editor
recognizes tables.

The field highlights each image reference, the same as the table editor
highlights the tables. The reference that holds the caret has a stronger
highlight.

### Ordinary images

The user draws arrows and labels over an ordinary image, for example over
a screenshot:

- The editor opens a new diagram with the image as its only shape, at the
  natural size of the image. The shape is locked, so it does not move
  while the user draws. Arrange > Unlock in draw.io unlocks it.
- The name input holds the name of the image, for example `screenshot`,
  or `screenshot-2` if a diagram already has this name.
- Save writes the diagram next to the image, as two files (see File
  format). The reference names the diagram instead of the image and keeps
  its other text, such as the RST options or the Markdown alt text. The
  image file stays.
- After the save, the reference is a diagram and gets the Edit diagram
  button.

### Project feature

The diagram editor is a project feature, `DRAWIO`. It is off by default.
By default, the editor loads its code from an external server, so a
project turns the feature on deliberately. Without the feature, the
fields have no diagram widget, and the pages make no requests to the
draw.io server. `ALL_FEATURES` turns `DRAWIO` on, the same as the other
features.

### Editor source

The project configuration chooses where the editor comes from:

| Configuration | Editor |
|---|---|
| nothing | The public editor `https://embed.diagrams.net`. Needs the internet every time. |
| `drawio_url="<address>"` | The editor at this address, for example a self-hosted one in a company network. |
| `drawio_editor="local"` | A local copy that StrictDoc downloads itself. Needs the internet once. |
| `drawio_path="<file or folder>"` | A local copy that the user brings: the `draw.war` file of a draw.io release, or the folder unpacked from it. For networks without access to GitHub. |

`drawio_editor` is `"online"` (the default) or `"local"`. `drawio_path`
makes the editor local, so `drawio_editor="local"` is optional with it.
`drawio_url` cannot be used together with a local editor.

A local editor works without the internet: the StrictDoc server serves
it. StrictDoc does not ship the draw.io editor in its package, because the
web app takes about 145 MB.

`drawio_editor="local"`:

- StrictDoc pins one version of draw.io, the version that the widget is
  tested with, and the SHA-256 checksum of its `draw.war`. The user cannot
  choose another version with this option: a newer draw.io could break the
  widget, and StrictDoc could not check the file. Another version goes
  through `drawio_path`.
- On the first server start, StrictDoc downloads `draw.war` of the pinned
  version from the releases of `jgraph/drawio` on GitHub, checks the
  checksum, and unpacks the file. The console shows the download. The
  next starts use the unpacked copy.
- If the download or the check fails, the server still starts. The
  console says what happened and how to use `drawio_path` instead. The
  diagram editor does not work until then.

## WHY

A diagram in a document is an image file. To change the diagram, the user
must find the source file, open it in a separate draw.io application,
export the image again, and put it in the right `_assets` folder. The
image and its source can drift apart, and a reviewer cannot tell which
source produced the image.

The StrictDoc project itself works this way: `invoke drawio` exports the
diagrams of `developer/drawio/` to `docs/_assets/*.drawio.png`.

A draw.io image with embedded diagram data is the image and its source in
one file. An editor in the field removes the manual export and the file
handling.

## HOW

The widget is a client-side script, `drawio_widget.js`, with
`drawio_widget.css`. The script registers with
`StrictDoc.fieldWidgets.register()` and implements `supports()`,
`scan()`, `forget()`, `blockAt()`, `edit()`, and `insert()`. The screens
load both files only when `ProjectConfig.is_activated_drawio()` is true:
the DRAWIO feature is on and StrictDoc runs as a server. The script tag
gives the editor address in `data-drawio-url`.

### draw.io embed mode

draw.io has an embed mode: the host page loads the editor in an iframe and
talks to it with `postMessage`. The data stays in the browser. The host
reads and writes the files.

Editor URL parameters:

- `embed=1` and `proto=json`: embed mode with the JSON protocol
- `spin=1`: a loading spinner until the host sends the diagram
- `noSaveBtn=1`: one Save and Exit button instead of Save
- `libraries=1`: shape libraries in the left panel
- `stealth=1`: turns off the features that need external web services,
  such as PDF export.

Message flow:

1. The editor sends `{event: 'init'}`.
2. The widget sends `{action: 'load', xml, title}`. For an existing
   diagram, `xml` is the image file as a data URI: draw.io reads the
   diagram data embedded in a PNG or SVG. For a new diagram, `xml` is
   empty.
3. Save and Exit: the editor sends `{event: 'save', xml, exit: true}`.
4. The widget asks for two exports, one after the other:
   `{action: 'export', format: 'xmlsvg'}`, then `format: 'xmlpng'`. Both
   formats embed the diagram data. The editor answers each with
   `{event: 'export', data}`, where `data` is a data URI of the image.
5. The widget sends both files to the server (see Server) and, for a new
   diagram, writes the reference.
6. Exit: the editor sends `{event: 'exit', modified}`, and the widget
   closes the modal.

The widget accepts a message only if `event.source` is the iframe window
and `event.origin` is the origin of the editor URL. The widget sends its
messages to that origin, not to `*`.

### Server

Three endpoints in `main_router.py` serve the widget. Each returns 412
when the DRAWIO feature is off.

| Endpoint | Purpose |
|---|---|
| `GET /actions/drawio/new_name` | A name `diagram-<number>` that no diagram in the folder of the node uses. With `next_to`, the name of the ordinary image, free in the folder of the image. |
| `GET /actions/drawio/open` | The file of a diagram as a data URI. When both files exist, the SVG file. For an ordinary image, the image. |
| `POST /actions/drawio/save` | Writes both files. With `path`, in place. With `name`, a new diagram in the folder of the node, or, with `next_to`, next to the ordinary image. |

The widget sends the MID of the node whose field holds the reference: the
node form has `requirement_mid`, the table view cell form has `node_mid`.
The server finds the document of the node, because a reference path is
relative to the document file. As a result, the widget works the same on
both screens, although their page URLs differ. A new node of the node form
is not in the index yet, so the widget also sends `document_mid` of the
form.

Paths and names:

- `get_drawio_diagram_stem()` accepts only a path that ends with
  `.drawio.svg`, `.drawio.png`, or `.drawio.*`.
- An ordinary image (`resolve_drawio_image_path()`) is a file of a
  supported format (`SUPPORTED_IMAGE_FORMATS`) that is not a diagram. The
  server never writes it.
- Both files of a reference, and an ordinary image, must be inside an
  assets folder that the asset manager tracks. The server rejects any other path, for example one with
  `..` that leads out. The server reads and writes only such files.
- A new diagram goes into the folder of the node, the same folder that the
  image upload uses (`resolve_uploaded_asset_subfolder()`): `_assets/<MID>`,
  `_assets/<UID>`, or `_assets`. For a new node of a document without MIDs,
  the server asks the user to save the node first, the same as the upload.
- A name can hold letters, digits, `_`, `-`, and `.`, and cannot start
  with `.`. The server replaces spaces with underscores. A name that a
  file already uses gives 409.
- Autogenerated (read-only) documents and nodes give 400.
- After a write, the server copies the project assets to the output
  folder, so the page shows the new image at once.

The free name depends on the files in the folder of the node, which only
the server knows. Another tab can take the name before the save, so the
save checks the name again.

### Ordinary image editing

The widget builds the diagram for an ordinary image itself
(`imageDiagram()`), so the result does not depend on how draw.io treats a
file without diagram data. The diagram has one shape with the style
`shape=image;image=data:<type>,<base64>;...;locked=1;`. draw.io separates
the style values with `;`, so the image goes in as `data:<type>,<base64>`,
the form that draw.io itself writes. The size comes from the image, which
the widget loads in an `Image` element; an image that the browser cannot
read gets 400 x 300 pixels.

The Draw on image button is a field button with another icon and title.
`field_widgets.js` has an optional widget hook for it,
`editButton(field, block)`: it returns `{icon, title}` for the edit
button of the block, or null for the pencil icon and `editTitle`. The
icon `draw-on-image` is in `components/field_widgets/icons.jinja`.

After the save, the widget writes the new path into the first line of the
reference with `replaceLines()`. The other lines, such as the RST
options, stay.

### Highlighting

The widget paints the references with the CSS Custom Highlight API, the
same as the table editor: `::highlight(sdoc-drawio)` for every reference
and `::highlight(sdoc-drawio-active)` for the reference that holds the
caret, in the colors of the tables. `scan()` and `forget()` update the
first highlight, `activate()` the second one. Ordinary images are
highlighted the same as diagrams: the highlight shows every reference that
has a button. On a focus loss, `activate()` gets null, so the stronger
highlight goes away.

### Local editor

`draw.war` is a ZIP archive: the static files of the draw.io web app plus
`WEB-INF` and `META-INF` for a Java server, which the editor in embed mode
does not need. The static files alone run the full embed protocol and make
no requests to other hosts.

- `ProjectConfig.validate_and_finalize()` resolves `drawio_path` against
  the project folder and checks it: a folder with `index.html`, or a ZIP
  file. A folder inside the project goes into `exclude_doc_paths` and
  `exclude_source_paths`: its Markdown and JavaScript files are not
  documents or source files of the project.
- With `drawio_editor="local"` and no `drawio_path`,
  `features/drawio/editor_app.py` downloads `draw.war` of the pinned
  version (`DRAWIO_VERSION`) into the StrictDoc cache once and checks
  `DRAWIO_WAR_SHA256`, the digest that GitHub shows for the file. A failed
  download or check leaves no file and prints an error with the
  `drawio_path` advice. `create_app()` then mounts nothing.
- `features/drawio/editor_app.py` returns the folder to serve. A folder is
  served as it is. A `draw.war` is unpacked into the StrictDoc cache
  without `WEB-INF` and `META-INF`. The cache folder depends on the path,
  the size, and the modification time of the file, so a server start
  reuses it, and a new `draw.war` is unpacked again. Unpacking a new copy
  removes the old ones. A marker file, written last, tells a complete
  copy from an interrupted one.
- `create_app()` mounts the folder at `/drawio` before the routers, because
  the last route of the main router matches every path.
- `get_drawio_url()` gives `/drawio/index.html`. The widget resolves the
  address against the page address, so the editor has the origin of
  StrictDoc.

### Modal

The modal is a `[data-js-modal]` backdrop with `sdoc-modal` in `#modal`,
the same markup as the table editor. In the table view,
`table_view_edit.js` ignores the events inside it. The iframe fills the
modal.

Keys and clicks inside the iframe do not reach the host page. Escape in
the header could close the modal through `modal.js` and lose the drawing,
so the backdrop stops Escape. The Exit button of draw.io and the Close
button of the header close the modal.

Until the editor sends `init`, the iframe is blank or shows only the
splash screen of draw.io, for example over a slow connection. The modal
covers the iframe with a loading message that names the host of the
editor. If the editor takes longer than 15 seconds, the message asks the
user to check the connection to that host.

The widget removes the iframe itself, and only after a successful save,
although the `save` event of draw.io has `exit: true`. As a result, a
failed save keeps the drawing.

An error before the editor opens, for example from `new_name` or `open`,
shows in a small modal with a Close button.

### Tests

- `tests/unit_server/strictdoc/server/30_drawio_diagrams/`: the three
  endpoints: new diagrams, the name check, a diagram outside the folder of
  the node with only a PNG file, drawing on an ordinary image, and the
  paths that the server rejects.
  `04_http_412_for_non_activated_features` checks 412.
- `tests/unit/strictdoc/core/test_project_config.py`: `drawio_url` and
  `drawio_path`.
- `tests/unit/strictdoc/features/drawio/test_editor_app.py`: a folder, a
  `draw.war` that is unpacked once, without the server parts, and again
  when the file changes, and the download from a local HTTP server: once,
  a wrong checksum, and a server that does not answer.
- End-to-end tests use a test double of the draw.io editor,
  `tests/end2end/helpers/drawio/fake_drawio/index.html`. It speaks the same
  protocol and runs on its own port, so it has another origin than
  StrictDoc, the same as the real editor. The page object is
  `tests/end2end/helpers/components/drawio_widget.py`.
  - `screens/document/field_widgets/drawio_diagrams/`: RST and Markdown,
    edit and insert, a name that a file already uses, drawing on an
    ordinary image, the highlights, the rendered SVG.
  - `screens/table/view_table_edit/edit_table_cell_statement_drawio_widget/`:
    the table view, Escape, and a node without MID and UID. The test double
    comes from `drawio_path`, so the StrictDoc server serves it.
