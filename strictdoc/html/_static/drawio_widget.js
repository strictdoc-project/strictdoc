// @relation(SDOC-SRS-208, scope=file)
//
// Diagram widget: the "drawio" widget of field_widgets.js. It opens the
// draw.io editor in a modal, so the user creates or edits a diagram inside
// an RST or Markdown field. The page loads the script only when the DRAWIO
// project feature is on.
//
// A diagram is an image with the draw.io diagram embedded in it, stored as
// two files with one name: <name>.drawio.svg and <name>.drawio.png. The
// browser shows the files as images, and draw.io opens them as diagrams.
// The widget finds the diagrams in the field text by the file name of an
// image reference (see findDiagrams()), so it does not read the image files
// to decide.
//
// - Edit: the server reads the file of the diagram, the editor loads it,
// and Save writes both files in place. The field text stays as it is.
// - Insert: the modal header has a name input with a free name from the
// server. Save writes both files into the folder of the node, and the
// widget inserts the image reference as a block. A new diagram never
// overwrites a file: the save fails, the modal shows the error, and the
// drawing stays in the editor.
//
// draw.io embed mode: the editor runs in an iframe and talks to this page
// with postMessage and the JSON protocol (see
// https://www.drawio.com/doc/faq/embed-mode). The editor sends "init", the
// widget sends "load". On Save and Exit, the editor sends "save", and the
// widget asks for two exports, "xmlsvg" and "xmlpng", one after the other.
// Both formats embed the diagram data. Exit sends "exit".
// The widget accepts a message only from the iframe window and the editor
// origin, and sends its messages only to the editor origin.
//
// The modal is a [data-js-modal] backdrop in #modal, as the table editor:
// in the table view, table_view_edit.js ignores the events inside it. Keys
// and clicks inside the iframe do not reach this page. The backdrop stops
// Escape, so modal.js does not close the modal and lose the drawing; the
// Exit button of draw.io and the Close button of the header close it.

(() => {

  const fieldWidgets = window.StrictDoc.fieldWidgets;

  // The address of the draw.io editor from the project config (drawio_url).
  const EDITOR_URL = document.currentScript.dataset.drawioUrl;

  // The editor can take long to load, for example over a slow connection.
  // After this many milliseconds without the "init" message, the loading
  // message asks the user to check the connection.
  const SLOW_LOADING_DELAY = 15000;

  const NEW_NAME_URL = '/actions/drawio/new_name';
  const OPEN_URL = '/actions/drawio/open';
  const SAVE_URL = '/actions/drawio/save';

  //
  // Diagram references.
  //

  // A path that names a diagram: <name>.drawio.svg, <name>.drawio.png, or
  // the RST wildcard <name>.drawio.* (see SDOC-LLR-216).
  const DIAGRAM_PATH = /\.drawio\.(svg|png|\*)$/;

  // An RST image or figure directive, and its option lines, such as
  // ":alt:". The options are part of the block, so the edit button shows on
  // all lines of the directive.
  const RST_IMAGE = /^\s*\.\. (?:image|figure)::\s+(\S+)\s*$/;
  const RST_OPTION = /^\s+:[\w-]+:/;

  // A Markdown image alone on its line, with an optional title.
  const MARKDOWN_IMAGE = /^\s*!\[[^\]]*\]\(\s*([^)\s]+)(?:\s+"[^"]*")?\s*\)\s*$/;

  // Returns the diagram references of the field: {start, end, path}.
  function findDiagrams(lines, markup) {
    const diagrams = [];
    for (let line = 0; line < lines.length; line++) {
      const match = (markup === 'RST' ? RST_IMAGE : MARKDOWN_IMAGE).exec(lines[line]);
      if (!match || !DIAGRAM_PATH.test(match[1])) continue;
      let end = line;
      if (markup === 'RST') {
        while (end + 1 < lines.length && RST_OPTION.test(lines[end + 1])) end++;
      }
      diagrams.push({
        start: line,
        end,
        path: match[1]
      });
      line = end;
    }
    return diagrams;
  }

  // The reference of a new diagram. `path` has no extension (see the save
  // endpoint). Markdown has no wildcard, so it names the SVG file.
  function diagramReference(markup, path) {
    return markup === 'RST' ? `.. image:: ${path}.*` : `![](${path}.svg)`;
  }

  //
  // Server.
  //

  // The node of the field and its document. The node form has
  // requirement_mid and document_mid, the table view cell form has node_mid.
  // The server finds the document by the node, and a new node of the node
  // form by document_mid.
  function nodeOf(field) {
    const form = field.closest('form');
    const nodeMid = form?.querySelector('[name="requirement_mid"], [name="node_mid"]')?.value;
    if (!nodeMid) return null;
    return {
      node_mid: nodeMid,
      document_mid: form.querySelector('[name="document_mid"]')?.value ?? '',
    };
  }

  // Returns the JSON of the response. Throws an Error with the message of
  // the server for an error response.
  async function request(url, options = {}) {
    const response = await fetch(url, options);
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || `The server answered ${response.status}.`);
    return data;
  }

  // The node parameters without the empty ones: a node of the table view
  // has no document_mid.
  function nodeParams(node) {
    return Object.entries(node).filter(([, value]) => value !== '');
  }

  function query(params) {
    return new URLSearchParams(nodeParams(params)).toString();
  }

  function saveBody(node, blobs, key, value) {
    const body = new FormData();
    nodeParams(node).forEach(([param, paramValue]) => body.append(param, paramValue));
    body.append(key, value);
    body.append('svg', blobs.svg, 'diagram.svg');
    body.append('png', blobs.png, 'diagram.png');
    return body;
  }

  function dataUriToBlob(uri) {
    const comma = uri.indexOf(',');
    const header = uri.slice(5, comma);
    const body = uri.slice(comma + 1);
    const type = header.split(';')[0];
    const bytes = header.endsWith(';base64') ?
      Uint8Array.from(atob(body), (char) => char.charCodeAt(0)) :
      new TextEncoder().encode(decodeURIComponent(body));
    return new Blob([bytes], {
      type
    });
  }

  //
  // Modal.
  //

  function createElement(tag, className, testId) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (testId) element.dataset.testid = testId;
    return element;
  }

  // Opens the modal with the draw.io editor.
  // - title: the header text.
  // - name: the name input value for a new diagram, or null.
  // - fileName: the file name that the header shows for an existing
  // diagram, or null.
  // - data: the diagram file as a data URI, or '' for a new diagram.
  // - onSave(blobs, name): stores the files, {svg, png}. Throws an Error to
  // keep the modal open and show its message.
  function openEditor({
    title,
    name,
    fileName,
    data,
    onSave
  }) {
    const editorUrl = new URL(EDITOR_URL);
    const editorOrigin = editorUrl.origin;
    for (const [key, value] of Object.entries({
        embed: '1',
        proto: 'json',
        spin: '1',
        noSaveBtn: '1',
        libraries: '1',
        stealth: '1',
      })) {
      editorUrl.searchParams.set(key, value);
    }

    const backdrop = createElement('sdoc-backdrop', 'drawio-backdrop', 'drawio-modal');
    backdrop.setAttribute('data-js-modal', '');
    // Focusable, so a click on the header keeps the focus in the modal (see
    // createModal() in table_editor.js).
    backdrop.tabIndex = -1;

    const modal = createElement('sdoc-modal');
    modal.setAttribute('context', 'drawio');

    const header = createElement('sdoc-modal-header', 'drawio-header');
    const heading = createElement('span', 'drawio-title');
    heading.textContent = title;
    header.append(heading);

    let nameInput = null;
    if (name !== null) {
      nameInput = createElement('input', 'drawio-name', 'drawio-name-input');
      nameInput.type = 'text';
      nameInput.value = name;
      nameInput.setAttribute('aria-label', 'Diagram name');
      const suffix = createElement('span', 'drawio-file-suffix');
      suffix.textContent = '.drawio.svg';
      header.append(nameInput, suffix);
    } else {
      const file = createElement('span', 'drawio-file', 'drawio-file-name');
      file.textContent = fileName;
      header.append(file);
    }

    const closeButton = createElement('button', 'action_button drawio-close', 'drawio-close');
    closeButton.type = 'button';
    closeButton.textContent = 'Close';
    header.append(closeButton);

    const error = createElement('sdoc-modal-message', 'drawio-error', 'drawio-error');
    error.hidden = true;

    const content = createElement('sdoc-modal-content', 'drawio-content');
    const frame = createElement('iframe', 'drawio-frame', 'drawio-frame');
    frame.title = 'draw.io editor';
    frame.src = editorUrl.toString();

    // Until the editor sends "init", the iframe is blank or shows only the
    // splash screen of draw.io, so the modal shows its own message over it.
    const loading = createElement('div', 'drawio-loading', 'drawio-loading');
    const loadingText = createElement('div');
    loadingText.textContent = `Loading the draw.io editor from ${editorUrl.host}...`;
    const slowText = createElement('div', 'drawio-loading-slow', 'drawio-loading-slow');
    slowText.textContent = `This takes long. Check the connection to ${editorUrl.host}.`;
    slowText.hidden = true;
    loading.append(createElement('div', 'drawio-spinner'), loadingText, slowText);
    const slowTimer = setTimeout(() => {
      slowText.hidden = false;
    }, SLOW_LOADING_DELAY);

    content.append(frame, loading);

    modal.append(header, error, content);
    backdrop.append(modal);

    function post(message) {
      frame.contentWindow.postMessage(JSON.stringify(message), editorOrigin);
    }

    function showError(message) {
      error.textContent = message;
      error.hidden = false;
    }

    function close() {
      clearTimeout(slowTimer);
      window.removeEventListener('message', onMessage);
      backdrop.remove();
    }

    // The exports of one save: the SVG first, then the PNG.
    let exports = null;

    async function store() {
      const blobs = {
        svg: dataUriToBlob(exports.xmlsvg),
        png: dataUriToBlob(exports.xmlpng),
      };
      exports = null;
      try {
        await onSave(blobs, nameInput?.value.trim() ?? null);
        close();
      } catch (exception) {
        showError(exception.message);
        nameInput?.focus();
      }
    }

    function onMessage(event) {
      if (event.source !== frame.contentWindow || event.origin !== editorOrigin) return;
      let message;
      try {
        message = JSON.parse(event.data);
      } catch {
        return;
      }
      switch (message.event) {
        case 'init':
          clearTimeout(slowTimer);
          loading.remove();
          post({
            action: 'load',
            xml: data,
            title: fileName ?? `${name}.drawio.svg`,
          });
          break;
        case 'save':
          error.hidden = true;
          exports = {};
          post({
            action: 'export',
            format: 'xmlsvg',
            spinKey: 'saving'
          });
          break;
        case 'export':
          if (exports === null) break;
          if (exports.xmlsvg === undefined) {
            exports.xmlsvg = message.data;
            post({
              action: 'export',
              format: 'xmlpng',
              spinKey: 'saving'
            });
          } else {
            exports.xmlpng = message.data;
            store();
          }
          break;
        case 'exit':
          close();
          break;
      }
    }

    window.addEventListener('message', onMessage);
    closeButton.addEventListener('click', close);
    backdrop.addEventListener('keydown', (event) => {
      if (event.key === 'Escape') event.stopPropagation();
    });

    document.getElementById('modal').appendChild(backdrop);
    (nameInput ?? backdrop).focus();
  }

  //
  // Widget.
  //

  // field -> the diagram references of the field.
  const fieldDiagrams = new Map();

  // The diagram references in the fields, and the one that holds the caret,
  // painted with the CSS Custom Highlight API, the same as the tables of
  // table_editor.js (see drawio_widget.css).
  const HIGHLIGHT_DIAGRAM = 'sdoc-drawio';
  const HIGHLIGHT_ACTIVE_DIAGRAM = 'sdoc-drawio-active';
  const HAS_HIGHLIGHTS = typeof CSS !== 'undefined' && 'highlights' in CSS;

  function updateHighlights() {
    if (!HAS_HIGHLIGHTS) return;
    const ranges = [];
    for (const [field, diagrams] of fieldDiagrams) {
      for (const diagram of diagrams) {
        const range = fieldWidgets.lineRange(field, diagram.start, diagram.end);
        if (range) ranges.push(range);
      }
    }
    CSS.highlights.set(HIGHLIGHT_DIAGRAM, new Highlight(...ranges));
  }

  // A modal with a message, for an error before the editor opens.
  function openErrorModal(message) {
    const backdrop = createElement('sdoc-backdrop', 'drawio-backdrop', 'drawio-modal');
    backdrop.setAttribute('data-js-modal', '');
    backdrop.tabIndex = -1;
    const modal = createElement('sdoc-modal');
    modal.setAttribute('context', 'confirm');
    const header = createElement('sdoc-modal-header');
    header.textContent = 'Diagram';
    const text = createElement('sdoc-modal-message', 'drawio-error', 'drawio-error');
    text.textContent = message;
    const footer = createElement('sdoc-modal-footer');
    const button = createElement('button', 'action_button', 'drawio-close');
    button.type = 'button';
    button.textContent = 'Close';
    button.setAttribute('data-js-modal-cancel-button', '');
    footer.append(button);
    modal.append(header, text, footer);
    backdrop.append(modal);
    document.getElementById('modal').appendChild(backdrop);
    button.focus();
  }

  fieldWidgets.register({
    id: 'drawio',
    label: 'Diagram',
    editTitle: 'Edit diagram',
    // A diagram is a block. It does not fit in a cell of the table editor.
    supports: (markup, context) => context === 'field' && (markup === 'RST' || markup ===
      'Markdown'),

    scan(field, lines, markup) {
      fieldDiagrams.set(field, nodeOf(field) ? findDiagrams(lines, markup) : []);
      updateHighlights();
    },

    forget(field) {
      fieldDiagrams.delete(field);
      updateHighlights();
    },

    activate(field, diagram) {
      if (!HAS_HIGHLIGHTS) return;
      const range = diagram && fieldWidgets.lineRange(field, diagram.start, diagram.end);
      CSS.highlights.set(
        HIGHLIGHT_ACTIVE_DIAGRAM,
        range ? new Highlight(range) : new Highlight(),
      );
    },

    blockAt(field, line) {
      return fieldDiagrams.get(field)?.find(
        (diagram) => line >= diagram.start && line <= diagram.end,
      ) ?? null;
    },

    async edit(field, diagram) {
      const node = nodeOf(field);
      let opened;
      try {
        opened = await request(`${OPEN_URL}?${query({...node, path: diagram.path})}`);
      } catch (exception) {
        openErrorModal(exception.message);
        return;
      }
      openEditor({
        title: 'Edit diagram',
        name: null,
        fileName: diagram.path.split('/').pop(),
        data: opened.data,
        onSave: async (blobs) => {
          await request(SAVE_URL, {
            method: 'POST',
            body: saveBody(node, blobs, 'path', diagram.path),
          });
        },
      });
    },

    async insert(field, line) {
      const node = nodeOf(field);
      if (!node) {
        openErrorModal('Diagrams can be added only to the fields of a node.');
        return;
      }
      const markup = field.closest('form').querySelector('[name="document_markup"]').value;
      let suggested;
      try {
        suggested = await request(`${NEW_NAME_URL}?${query(node)}`);
      } catch (exception) {
        openErrorModal(exception.message);
        return;
      }
      openEditor({
        title: 'New diagram',
        name: suggested.name,
        fileName: null,
        data: '',
        onSave: async (blobs, name) => {
          const saved = await request(SAVE_URL, {
            method: 'POST',
            body: saveBody(node, blobs, 'name', name),
          });
          if (!field.isConnected) return;
          fieldWidgets.insertBlock(field, line, [diagramReference(markup, saved
            .path)]);
        },
      });
    },
  });

})();
