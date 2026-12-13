from jinja2 import Environment, FileSystemLoader, StrictUndefined

from strictdoc import environment


class RSTTemplates:
    # The templates produce RST, not HTML, so HTML escaping does not apply.
    jinja_environment = Environment(  # noqa: S701
        loader=FileSystemLoader(environment.get_path_to_rst_templates()),
        undefined=StrictUndefined,
    )
    # TODO: Check if this line is still needed (might be some older workaround).
    jinja_environment.globals.update(isinstance=isinstance)
    jinja_environment.trim_blocks = False
    jinja_environment.lstrip_blocks = False
    jinja_environment.keep_trailing_newline = True
