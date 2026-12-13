from typing import Any, Callable, Optional, Tuple

from jinja2 import (
    Environment,
    FileSystemBytecodeCache,
    FileSystemLoader,
    StrictUndefined,
    Template,
)
from markupsafe import Markup

from strictdoc import environment
from strictdoc.html.jinja.assert_extension import AssertExtension

# The size of the cache of loaded templates in each Jinja environment. -1
# means no limit: Jinja then uses a plain dict.
#
# The default cache is an LRU cache of 400 templates. Every cache hit moves
# the template to the end of a deque with deque.remove(), which scans all
# loaded templates. Every {% include %} is a cache hit, and a document page
# runs thousands of includes. StrictDoc has about 300 templates, so the LRU
# cache never evicts a template, and the reordering is wasted work. Without
# the limit, the export of the StrictDoc documentation is about 6% faster.
JINJA_TEMPLATE_CACHE_SIZE = -1


class JinjaEnvironment:
    environment: Environment

    def __init__(self, environment: Environment) -> None:
        self.environment = environment

    def get_template(self, *args: Any, **kwargs: Any) -> Template:
        return self.environment.get_template(*args, **kwargs)

    def render_template_as_markup(
        self, template: str, *args: Any, **kwargs: Any
    ) -> Markup:
        # Jinja escapes the variables of the template: autoescape=True.
        return Markup(  # noqa: S704
            self.environment.get_template(template).render(*args, **kwargs)
        )


class HTMLTemplates:
    """
    The Jinja templates of the HTML export.

    Jinja compiles a template when a run uses it for the first time. A Jinja
    bytecode cache keeps the compiled templates on disk, so that later runs
    only load them:

    - The cache is the default folder of Jinja. On POSIX systems, this is a
      folder of the current user in the temporary folder of the system:
      Jinja creates it with mode 0700 and refuses a folder that another user
      owns. On Windows, the temporary folder belongs to the user, and Jinja
      uses it directly. The cache holds compiled code, so other users must
      not write to it.
    - The cache key is the path to the template file, and Jinja compares a
      checksum of the template source on every load. As a result, all
      StrictDoc runs of a user share the cache, for all projects and output
      folders, and Jinja compiles a changed template again.
    - Jinja 3.1.2 and newer write a cache file to a temporary file and rename
      it, so parallel runs and worker processes can share the cache.

    An HTMLTemplates object can be sent to a worker process, for example in
    a task of the parallelizer. A Jinja environment cannot be pickled, and
    loading the templates again for every task would be slow. As a result,
    an HTMLTemplates object is pickled as a reference. Unpickling the
    reference returns the HTMLTemplates object of the receiving process:

    - In the main process and in a forked worker process, this is the
      object that the main process created last. Each HTMLTemplates object
      registers itself when it is created.
    - In a worker process that is not forked (spawn, for example on
      Windows), the first task creates the object, and later tasks reuse
      it. The new object loads the compiled templates from the bytecode
      cache.
    """

    def __init__(self) -> None:
        global _html_templates_of_this_process  # noqa: PLW0603

        self._jinja_environment: JinjaEnvironment = JinjaEnvironment(
            Environment(
                loader=FileSystemLoader(
                    environment.get_path_to_html_templates()
                ),
                undefined=StrictUndefined,
                extensions=[AssertExtension],
                autoescape=True,
                cache_size=JINJA_TEMPLATE_CACHE_SIZE,
                bytecode_cache=FileSystemBytecodeCache(),
            )
        )
        _html_templates_of_this_process = self

    @staticmethod
    def create() -> "HTMLTemplates":
        return HTMLTemplates()

    def __reduce__(self) -> Tuple[Callable[[], "HTMLTemplates"], Tuple[()]]:
        return _get_html_templates_of_this_process, ()

    def jinja_environment(self) -> JinjaEnvironment:
        return self._jinja_environment


# The HTMLTemplates object of this process. See HTMLTemplates for how worker
# processes use it.
_html_templates_of_this_process: Optional[HTMLTemplates] = None


def _get_html_templates_of_this_process() -> HTMLTemplates:
    if _html_templates_of_this_process is not None:
        return _html_templates_of_this_process
    return HTMLTemplates()
