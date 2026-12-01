"""
@relation(SDOC-LLR-231, SDOC-LLR-232, scope=file)
"""

import base64
import shutil
from pathlib import Path
from typing import Optional

from fastapi.testclient import TestClient
from httpx import Response

from strictdoc.cli.commands.server_config import ServerCLICommandConfig
from strictdoc.core.project_config import ProjectConfig, ProjectConfigLoader
from strictdoc.server.app import create_app

PATH_TO_THIS_TEST_FOLDER = Path(__file__).parent
DOCUMENT_MID = "7d0b1a0e6c3a4a1f9c55e0f1d6b2a901"
NODE_MID = "0a4f7c1e2b3d4e5f8a9b0c1d2e3f4a5b"
SVG = b'<svg xmlns="http://www.w3.org/2000/svg" content="diagram"/>'
PNG = b"png with diagram"


def test_drawio_endpoints(tmp_path: Path) -> None:
    input_path = tmp_path / "input"
    (input_path / "_assets").mkdir(parents=True)
    shutil.copyfile(
        PATH_TO_THIS_TEST_FOLDER / "document.sdoc",
        input_path / "document.sdoc",
    )
    (input_path / "_assets" / "shared.drawio.png").write_bytes(b"old png")
    (input_path / "_assets" / "screen shot.png").write_bytes(b"screenshot")
    (tmp_path / "outside.drawio.svg").write_bytes(b"<svg/>")

    server_config = ServerCLICommandConfig(
        debug=False,
        command="server",
        input_path=str(input_path),
        output_path=str(tmp_path / "output"),
        config=str(PATH_TO_THIS_TEST_FOLDER / "strictdoc_config.py"),
        reload=False,
        host="127.0.0.1",
        port=8001,
    )
    project_config: ProjectConfig = (
        ProjectConfigLoader.load_using_server_config(server_config)
    )
    client = TestClient(create_app(project_config=project_config))

    def save(
        *,
        name: Optional[str] = None,
        path: Optional[str] = None,
        next_to: Optional[str] = None,
    ) -> Response:
        data = {"node_mid": NODE_MID, "document_mid": DOCUMENT_MID}
        if name is not None:
            data["name"] = name
        if path is not None:
            data["path"] = path
        if next_to is not None:
            data["next_to"] = next_to
        return client.post(
            "/actions/drawio/save",
            data=data,
            files={
                "svg": ("diagram.svg", SVG, "image/svg+xml"),
                "png": ("diagram.png", PNG, "image/png"),
            },
        )

    def open_diagram(path: str) -> Response:
        return client.get(
            "/actions/drawio/open",
            params={"node_mid": NODE_MID, "path": path},
        )

    def new_name(next_to: Optional[str] = None) -> str:
        params = {"node_mid": NODE_MID}
        if next_to is not None:
            params["next_to"] = next_to
        response = client.get("/actions/drawio/new_name", params=params)
        assert response.status_code == 200
        return response.json()["name"]

    node_folder = input_path / "_assets" / NODE_MID

    # A new diagram goes into the folder of the node, as two files.
    assert new_name() == "diagram-1"
    response = save(name="diagram-1")
    assert response.status_code == 200
    assert response.json() == {"path": f"./_assets/{NODE_MID}/diagram-1.drawio"}
    assert (node_folder / "diagram-1.drawio.svg").read_bytes() == SVG
    assert (node_folder / "diagram-1.drawio.png").read_bytes() == PNG
    served = client.get(f"/input/_assets/{NODE_MID}/diagram-1.drawio.svg")
    assert served.status_code == 200
    assert served.content == SVG

    # A new diagram never overwrites a file.
    assert new_name() == "diagram-2"
    response = save(name="diagram-1")
    assert response.status_code == 409
    assert response.json() == {
        "detail": "A diagram with the name diagram-1 already exists."
    }

    # Spaces become underscores, as for uploaded images. A name cannot
    # leave the folder of the node.
    response = save(name="my flow")
    assert response.status_code == 200
    assert (node_folder / "my_flow.drawio.svg").is_file()
    for bad_name_ in ("../escape", ".hidden", ""):
        assert save(name=bad_name_).status_code == 400

    # The editor opens the SVG file of a diagram.
    response = open_diagram(f"./_assets/{NODE_MID}/diagram-1.drawio.*")
    assert response.status_code == 200
    assert response.json() == {
        "data": "data:image/svg+xml;base64," + base64.b64encode(SVG).decode()
    }

    # An existing diagram outside the folder of the node is overwritten in
    # place, and its missing SVG file is added next to it.
    response = open_diagram("_assets/shared.drawio.png")
    assert response.json() == {
        "data": "data:image/png;base64," + base64.b64encode(b"old png").decode()
    }
    response = save(path="_assets/shared.drawio.png")
    assert response.status_code == 200
    assert response.json() == {"path": None}
    assert (input_path / "_assets" / "shared.drawio.png").read_bytes() == PNG
    assert (input_path / "_assets" / "shared.drawio.svg").read_bytes() == SVG

    # A reference outside an assets folder is rejected.
    for bad_path_ in ("../outside.drawio.svg", "document.drawio.svg"):
        assert open_diagram(bad_path_).status_code == 400
        assert save(path=bad_path_).status_code == 400
    assert (tmp_path / "outside.drawio.svg").read_bytes() == b"<svg/>"
    # An ordinary image is never overwritten in place.
    assert save(path="_assets/picture.png").status_code == 400

    assert open_diagram("_assets/missing.drawio.svg").status_code == 404

    # Drawing on an ordinary image: the editor gets the image, and the new
    # diagram goes next to the image, under the name of the image.
    response = open_diagram("_assets/screen shot.png")
    assert response.json() == {
        "data": "data:image/png;base64,"
        + base64.b64encode(b"screenshot").decode()
    }
    assert new_name(next_to="_assets/screen shot.png") == "screen_shot"
    response = save(name="screen_shot", next_to="_assets/screen shot.png")
    assert response.status_code == 200
    assert response.json() == {"path": "_assets/screen_shot.drawio"}
    assert (input_path / "_assets" / "screen_shot.drawio.svg").read_bytes() == (
        SVG
    )
    assert (input_path / "_assets" / "screen shot.png").read_bytes() == (
        b"screenshot"
    )
    assert new_name(next_to="_assets/screen shot.png") == "screen_shot-2"
    assert (
        save(name="screen_shot", next_to="_assets/screen shot.png").status_code
        == 409
    )

    # Only an ordinary image of the project can be drawn on.
    for bad_image_ in (
        "_assets/shared.drawio.svg",
        "_assets/notes.txt",
        "../outside.png",
    ):
        assert save(name="drawing", next_to=bad_image_).status_code == 400, (
            bad_image_
        )
