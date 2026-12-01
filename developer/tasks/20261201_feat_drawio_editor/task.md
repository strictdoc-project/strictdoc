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

Exit in the draw.io editor closes the modal. The field and the files stay
as they were.

The widget works in fields with RST or Markdown markup, the same as the
other field widgets. HTML markup comes later (see Later).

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

- Any image: every image reference gets the edit button, not only the
  file names of the pattern. The editor opens the image file. If the file
  holds draw.io data, the user edits the diagram. Otherwise, the image is
  a picture in a new diagram, and the user draws arrows and labels over
  it, for example on a screenshot. The widget still finds the references
  in the field text only and does not read the image files to decide.
  To decide at that stage: where the result of an ordinary image goes,
  for example a new `<name>.drawio.svg` next to the original image, with
  the reference changed to it.
- HTML markup: the widget also works with `<img src="...">` in fields
  with HTML markup. The field widgets do not work with HTML markup yet,
  so this part first needs a change in `field_widgets.js`, a component
  that all widgets share.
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
`scan()`, `blockAt()`, `edit()`, and `insert()`. The screens load both
files in server mode only.

### draw.io embed mode

draw.io has an embed mode: the host page loads the editor in an iframe and
talks to it with `postMessage`. The data stays in the browser. The host
reads and writes the files.

Editor URL parameters:

- `embed=1` and `proto=json`: embed mode with the JSON protocol
- `spin=1`: a loading spinner until the host sends the diagram
- `noSaveBtn=1`: one Save and Exit button instead of Save
- `libraries=1`: shape libraries in the left panel
- `lang`, `ui`, `dark`: language and theme of the editor
- `stealth=1`: turns off the features that need external web services,
  such as PDF export.

Message flow:

1. The editor sends `{event: 'init'}`.
2. The widget sends `{action: 'load', xml, title}`. For an existing
   diagram, `xml` is the image file as a data URI: draw.io reads the
   diagram data embedded in a PNG or SVG. For a new diagram, `xml` is
   empty.
3. Save and Exit: the editor sends `{event: 'save', xml, exit: true}`.
4. The widget sends `{action: 'export', format}` for each file that it
   stores: `xmlsvg` for the SVG and `xmlpng` for the PNG. Both formats
   embed the diagram data. The editor answers
   `{event: 'export', data}`, where `data` is a data URI of the image.
5. The widget stores the files (see Storage) and writes the reference.
6. Exit: the editor sends `{event: 'exit', modified}`, and the widget
   closes the modal.

The widget accepts a message only if `event.source` is the iframe window
and `event.origin` is the origin of the editor URL. The widget sends its
messages to that origin, not to `*`.

### Storage

A new diagram goes through the existing `/actions/document/upload_asset`
endpoint (SDOC-LLR-215). The endpoint:

- accepts SVG and PNG, so `<name>.drawio.svg` and `<name>.drawio.png`
  pass the format check
- takes both files in one request. For an SVG and a PNG with the same
  stem, the endpoint returns the RST wildcard path `<name>.drawio.*`
- writes the file into the folder of the node, `_assets/<MID or UID>/`,
  and overwrites a file with the same name. A new diagram must not
  overwrite a file, so the endpoint needs a mode that rejects an existing
  name, and the widget uses this mode.
- copies the file to the output folder, so the server shows the new image
  at once
- rejects an upload for a new node of a document without MIDs, until the
  user saves the node.

An existing diagram is overwritten at the path of its reference. The
upload endpoint writes only into the folder of the node, so the server
needs a way to write a file at a given asset path: a new endpoint or a new
parameter of the upload endpoint. The server:

- resolves the reference path against the folder of the document
- writes only inside an `_assets` folder that the asset manager tracks,
  and rejects any other path, for example one with `..` that leads out
- applies the same format check and the same read-only (autogen) check as
  the upload endpoint
- copies the files to the output folder, so the server shows the new image
  at once.

The free name for a new diagram depends on the files in the folder of the
node, which only the server knows. The widget asks the server for the
name when the modal opens. Another tab can take the name before the
save, so the check on save stays.

The modal keeps the iframe open until the files are stored. The `save`
event of draw.io has `exit: true`, but the widget removes the iframe
itself, only after a successful save. As a result, a failed save keeps the
drawing.

To edit an existing diagram, the widget fetches the image from the server.
The reference path is relative to the document, so the widget resolves it
against the URL of the document page.

### Modal

The modal uses the `sdoc-backdrop` / `sdoc-modal` markup of the table
editor and goes into `#modal`. The iframe fills the modal. Keys and clicks
inside the iframe do not reach the host page. As a result, Escape and
Cancel of `modal.js` work only outside the iframe, and the draw.io Exit
button closes the editor.

In the table view, `table_view_edit.js` ignores events inside
`[data-js-modal]`, the same as for the table editor.
