// @relation(SDOC-SRS-208, SDOC-SRS-214, scope=file)
//
// Diagram widget: the "drawio" widget of field_widgets.js. It opens the
// draw.io editor in a modal, so the user creates or edits a diagram inside
// an RST or Markdown field. The page loads the script only when the DRAWIO
// project feature is on.
//
// A diagram is an image with the draw.io diagram embedded in it, stored as
// two files with one name: <name>.drawio.svg and <name>.drawio.png. The
// browser shows the files as images, and draw.io opens them as diagrams.
// The widget finds the image references in the field text (see
// findImages()). A reference is a diagram by the file name of the image, so
// the widget does not read the image files to decide.
//
// - Edit a diagram: the server reads the file of the diagram, the editor
// loads it, and Save writes both files in place. The field text stays as
// it is.
// - Draw on an ordinary image, such as a screenshot: the widget builds a
// new diagram with the image as a locked bottom shape (see
// imageDiagram()). Save writes the diagram next to the image, under the
// name from the modal header, and the reference names the diagram
// instead of the image. The image file stays.
// - Insert: the modal header has a name input with a free name from the
// server. Save writes both files into the folder of the node, and the
// widget inserts the image reference as a block.
// A new diagram never overwrites a file: the save fails, the modal shows
// the error, and the drawing stays in the editor.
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

  // The address of the draw.io editor from the project config: drawio_url,
  // or the path of the local editor that the StrictDoc server serves
  // (drawio_path). A path is resolved against the page address.
  const EDITOR_URL = document.currentScript.dataset.drawioUrl;

  // The editor can take long to load, for example over a slow connection.
  // After this many milliseconds without the "init" message, the loading
  // message asks the user to check the connection.
  const SLOW_LOADING_DELAY = 15000;

  const NEW_NAME_URL = '/actions/drawio/new_name';
  const OPEN_URL = '/actions/drawio/open';
  const SAVE_URL = '/actions/drawio/save';

  //
  // Image references.
  //

  // A path that names a diagram: <name>.drawio.svg, <name>.drawio.png, or
  // the RST wildcard <name>.drawio.* (see SDOC-LLR-216).
  const DIAGRAM_PATH = /\.drawio\.(svg|png|\*)$/;

  // A path that names an ordinary image of a supported format
  // (strictdoc/core/image_formats.py), in the project. An image from
  // another site is not a file of the project.
  const IMAGE_PATH = /^(?![a-z][a-z\d+.-]*:)[^?#]*\.(svg|png|gif|jpe?g|webp|avif)$/i;

  // An RST image or figure directive, and its option lines, such as
  // ":alt:". The options are part of the block, so the edit button shows on
  // all lines of the directive.
  const RST_IMAGE = /^\s*\.\. (?:image|figure)::\s+(\S+)\s*$/;
  const RST_OPTION = /^\s+:[\w-]+:/;

  // A Markdown image alone on its line, with an optional title.
  const MARKDOWN_IMAGE = /^\s*!\[[^\]]*\]\(\s*([^)\s]+)(?:\s+"[^"]*")?\s*\)\s*$/;

  // Returns the image references of the field: {start, end, path,
  // diagram}. `diagram` is true for a draw.io diagram, false for an
  // ordinary image.
  // @relation(SDOC-LLR-228, scope=function)
  function findImages(lines, markup) {
    const images = [];
    for (let line = 0; line < lines.length; line++) {
      const match = (markup === 'RST' ? RST_IMAGE : MARKDOWN_IMAGE).exec(lines[line]);
      if (!match) continue;
      const diagram = DIAGRAM_PATH.test(match[1]);
      if (!diagram && !IMAGE_PATH.test(match[1])) continue;
      let end = line;
      if (markup === 'RST') {
        while (end + 1 < lines.length && RST_OPTION.test(lines[end + 1])) end++;
      }
      images.push({
        start: line,
        end,
        path: match[1],
        diagram
      });
      line = end;
    }
    return images;
  }

  // The reference of a new diagram. `path` has no extension (see the save
  // endpoint). Markdown has no wildcard, so it names the SVG file.
  // @relation(SDOC-LLR-227, scope=function)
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

  // `fields`: the save parameters, such as {path} or {name}.
  function saveBody(node, blobs, fields) {
    const body = new FormData();
    nodeParams(node).forEach(([param, value]) => body.append(param, value));
    Object.entries(fields).forEach(([param, value]) => body.append(param, value));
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

  // The size of the image in pixels. An image that the browser cannot
  // read gets a default size, and the user resizes it in the editor.
  function imageSize(uri) {
    return new Promise((resolve) => {
      const image = new Image();
      image.onload = () => resolve({
        width: image.naturalWidth || 400,
        height: image.naturalHeight || 300,
      });
      image.onerror = () => resolve({
        width: 400,
        height: 300
      });
      image.src = uri;
    });
  }

  // A new diagram with the image as its only shape, at the natural size of
  // the image. The shape is locked, so it does not move while the user
  // draws over it. Arrange > Unlock in draw.io unlocks it. The style
  // separates its values with ";", so the image goes into the style as
  // "data:<type>,<base64>", the form that draw.io itself writes.
  // @relation(SDOC-LLR-232, scope=function)
  function imageDiagram(uri, size) {
    const type = uri.slice(5, uri.indexOf(';'));
    const base64 = uri.slice(uri.indexOf(',') + 1);
    const style = `shape=image;image=data:${type},${base64};imageAspect=0;aspect=fixed;locked=1;`;
    return '<mxfile><diagram name="Page-1"><mxGraphModel><root>' +
      '<mxCell id="0"/><mxCell id="1" parent="0"/>' +
      `<mxCell id="image" style="${style}" vertex="1" parent="1">` +
      `<mxGeometry x="0" y="0" width="${size.width}" height="${size.height}" as="geometry"/>` +
      '</mxCell></root></mxGraphModel></diagram></mxfile>';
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
  // @relation(SDOC-LLR-229, SDOC-LLR-230, scope=function)
  function openEditor({
    title,
    name,
    fileName,
    data,
    onSave
  }) {
    const editorUrl = new URL(EDITOR_URL, window.location.href);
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

  // field -> the image references of the field (see findImages()).
  const fieldImages = new Map();

  // The image references in the fields, and the one that holds the caret,
  // painted with the CSS Custom Highlight API, the same as the tables of
  // table_editor.js (see drawio_widget.css).
  const HIGHLIGHT_IMAGE = 'sdoc-drawio';
  const HIGHLIGHT_ACTIVE_IMAGE = 'sdoc-drawio-active';
  const HAS_HIGHLIGHTS = typeof CSS !== 'undefined' && 'highlights' in CSS;

  function updateHighlights() {
    if (!HAS_HIGHLIGHTS) return;
    const ranges = [];
    for (const [field, images] of fieldImages) {
      for (const image of images) {
        const range = fieldWidgets.lineRange(field, image.start, image.end);
        if (range) ranges.push(range);
      }
    }
    CSS.highlights.set(HIGHLIGHT_IMAGE, new Highlight(...ranges));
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

  function markupOf(field) {
    return field.closest('form').querySelector('[name="document_markup"]').value;
  }

  async function editDiagram(field, diagram) {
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
          body: saveBody(node, blobs, {
            path: diagram.path
          }),
        });
      },
    });
  }

  // @relation(SDOC-LLR-232, scope=function)
  async function drawOnImage(field, image) {
    const node = nodeOf(field);
    let opened;
    let suggested;
    try {
      [opened, suggested] = await Promise.all([
        request(`${OPEN_URL}?${query({...node, path: image.path})}`),
        request(`${NEW_NAME_URL}?${query({...node, next_to: image.path})}`),
      ]);
    } catch (exception) {
      openErrorModal(exception.message);
      return;
    }
    const size = await imageSize(opened.data);
    openEditor({
      title: 'Draw on image',
      name: suggested.name,
      fileName: null,
      data: imageDiagram(opened.data, size),
      onSave: async (blobs, name) => {
        const saved = await request(SAVE_URL, {
          method: 'POST',
          body: saveBody(node, blobs, {
            name,
            next_to: image.path
          }),
        });
        if (!field.isConnected) return;
        // The reference keeps its other text, such as the RST options or
        // the Markdown alt text, and names the diagram.
        const path = markupOf(field) === 'RST' ? `${saved.path}.*` : `${saved.path}.svg`;
        const line = field.innerText.split('\n')[image.start];
        fieldWidgets.replaceLines(field, image.start, image.start, [
          line.replace(image.path, path),
        ]);
      },
    });
  }

  fieldWidgets.register({
    id: 'drawio',
    label: 'Diagram',
    editTitle: 'Edit diagram',
    // A diagram is a block. It does not fit in a cell of the table editor.
    supports: (markup, context) => context === 'field' && (markup === 'RST' || markup ===
      'Markdown'),

    scan(field, lines, markup) {
      fieldImages.set(field, nodeOf(field) ? findImages(lines, markup) : []);
      updateHighlights();
    },

    forget(field) {
      fieldImages.delete(field);
      updateHighlights();
    },

    activate(field, image) {
      if (!HAS_HIGHLIGHTS) return;
      const range = image && fieldWidgets.lineRange(field, image.start, image.end);
      CSS.highlights.set(
        HIGHLIGHT_ACTIVE_IMAGE,
        range ? new Highlight(range) : new Highlight(),
      );
    },

    blockAt(field, line) {
      return fieldImages.get(field)?.find(
        (image) => line >= image.start && line <= image.end,
      ) ?? null;
    },

    editButton(field, image) {
      return image.diagram ? null : {
        icon: 'draw-on-image',
        title: 'Draw on image'
      };
    },

    edit(field, image) {
      if (image.diagram) editDiagram(field, image);
      else drawOnImage(field, image);
    },

    async insert(field, line) {
      const node = nodeOf(field);
      if (!node) {
        openErrorModal('Diagrams can be added only to the fields of a node.');
        return;
      }
      const markup = markupOf(field);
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
            body: saveBody(node, blobs, {
              name
            }),
          });
          if (!field.isConnected) return;
          fieldWidgets.insertBlock(field, line, [diagramReference(markup, saved
            .path)]);
        },
      });
    },
  });

})();
