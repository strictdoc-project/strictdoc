"""
@relation(SDOC-SRS-72, scope=file)
"""

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, List, Optional

from reqif.parser import ReqIFParser, ReqIFZParser

from strictdoc.core.project_config import ProjectConfig
from strictdoc.formats.reqif.p01_sdoc.reqif_to_sdoc_converter import (
    P01_ReqIFToSDocConverter,
)
from strictdoc.formats.reqif.sdoc_reqif_fields import ReqIFProfile
from strictdoc.formats.sdoc.models.document import SDocDocument

if TYPE_CHECKING:
    from reqif.reqif_bundle import ReqIFBundle, ReqIFZBundle


@dataclass
class ReqIFImportOptions:
    input_path: str
    reqif_profile: str
    reqif_enable_mid: bool
    reqif_import_markup: Optional[str]


class ReqIFImport:
    @staticmethod
    def import_from_file(
        import_config: ReqIFImportOptions, project_config: ProjectConfig
    ) -> List[SDocDocument]:
        converter = ReqIFImport.select_reqif_profile(import_config)

        assert Path(import_config.input_path).is_file(), (
            import_config.input_path
        )

        documents: List[SDocDocument]
        if import_config.input_path.endswith(".reqifz"):
            reqifz_bundle: ReqIFZBundle = ReqIFZParser.parse(
                import_config.input_path
            )
            assert len(reqifz_bundle.reqif_bundles) > 0
            documents = converter.convert_reqif_bundle(
                next(iter(reqifz_bundle.reqif_bundles.values())),
                enable_mid=import_config.reqif_enable_mid
                or project_config.reqif_enable_mid,
                import_markup=import_config.reqif_import_markup
                if import_config.reqif_import_markup is not None
                else project_config.reqif_import_markup,
            )
        else:
            reqif_bundle: ReqIFBundle = ReqIFParser.parse(
                import_config.input_path
            )
            documents = converter.convert_reqif_bundle(
                reqif_bundle,
                enable_mid=import_config.reqif_enable_mid
                or project_config.reqif_enable_mid,
                import_markup=import_config.reqif_import_markup
                if import_config.reqif_import_markup is not None
                else project_config.reqif_import_markup,
            )
        return documents

    @staticmethod
    def select_reqif_profile(
        import_config: ReqIFImportOptions,
    ) -> P01_ReqIFToSDocConverter:
        if (
            import_config.reqif_profile is None
            or import_config.reqif_profile == ReqIFProfile.P01_SDOC
        ):
            return P01_ReqIFToSDocConverter()
        msg = f"Unsupported profile: {import_config.reqif_profile}"
        raise NotImplementedError(msg)
