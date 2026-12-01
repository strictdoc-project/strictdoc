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
| In the image reference of a diagram | Edit (pencil icon), next to the first line of the reference | Opens the diagram in the draw.io editor. |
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

### Diagram references

The widget finds diagrams by the file name in the image reference. A
reference is a diagram if its path ends with `.drawio.svg`,
`.drawio.png`, or `.drawio.*`. The widget does not read the image files to
find diagrams, so it recognizes them in the field text at once, the same
way the table editor recognizes tables. Other image references get no
edit button.

The field highlights each diagram reference, the same as the table editor
highlights the tables. The reference that holds the caret has a stronger
highlight.

### Project feature

The diagram editor is a project feature, `DRAWIO`. It is off by default.
By default, the editor loads its code from an external server, so a
project turns the feature on deliberately. Without the feature, the
fields have no diagram widget, and the pages make no requests to the
draw.io server. `ALL_FEATURES` turns `DRAWIO` on, the same as the other
features.

### Editor source

The project configuration option `drawio_url` holds the address of the
draw.io editor. Without it, the widget uses `https://embed.diagrams.net`.
The address can point to a self-hosted editor, for example the
`jgraph/drawio` Docker container on the local machine or in a company
network. Then the editor code does not come from the internet. StrictDoc
does not ship the draw.io editor.

A local copy of the draw.io editor is a later stage (see Later).

### Later

These parts belong to the feature, but come after the first version of
the editor works:

- Any image: every image reference gets a button, not only the file names
  of the pattern. For an ordinary image, the button has another icon and
  another title than the edit button of a diagram. The editor opens the image file. If the file
  holds draw.io data, the user edits the diagram. Otherwise, the image is
  a picture in a new diagram, and the user draws arrows and labels over
  it, for example on a screenshot. The widget still finds the references
  in the field text only and does not read the image files to decide.
  To decide at that stage: where the result of an ordinary image goes,
  for example a new `<name>.drawio.svg` next to the original image, with
  the reference changed to it.
- Local editor: the StrictDoc server serves a local copy of the draw.io
  web app that the user provides. The draw.io web app is large, so the
  user decides if the project needs it. The cost of this option is
  estimated at the end of the task.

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
| `GET /actions/drawio/new_name` | A name `diagram-<number>` that no diagram in the folder of the node uses. |
| `GET /actions/drawio/open` | The file of a diagram as a data URI. When both files exist, the SVG file. |
| `POST /actions/drawio/save` | Writes both files. With `path`, in place. With `name`, a new diagram in the folder of the node. |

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
- Both files of a reference must be inside an assets folder that the asset
  manager tracks. The server rejects any other path, for example one with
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

### Highlighting

The widget paints the references with the CSS Custom Highlight API, the
same as the table editor: `::highlight(sdoc-drawio)` for every reference
and `::highlight(sdoc-drawio-active)` for the reference that holds the
caret, in the colors of the tables. `scan()` and `forget()` update the
first highlight, `activate()` the second one. On a focus loss,
`activate()` gets null, so the stronger highlight goes away.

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
  the node with only a PNG file, and the paths that the server rejects.
  `04_http_412_for_non_activated_features` checks 412.
- `tests/unit/strictdoc/core/test_project_config.py`: `drawio_url`.
- End-to-end tests use a test double of the draw.io editor,
  `tests/end2end/helpers/drawio/fake_drawio/index.html`. It speaks the same
  protocol and runs on its own port, so it has another origin than
  StrictDoc, the same as the real editor. The page object is
  `tests/end2end/helpers/components/drawio_widget.py`.
  - `screens/document/field_widgets/drawio_diagrams/`: RST and Markdown,
    edit and insert, a name that a file already uses, the rendered SVG.
  - `screens/table/view_table_edit/edit_table_cell_statement_drawio_widget/`:
    the table view, Escape, and a node without MID and UID.
