from utils.traversal import vc_args


@vc_args(ctx=True)
class BaseProcessor:
    """Common base for type processors.

    Its presence gives every processor the namespace the traversal keys child
    results and derived data by.
    """

    #: Every node must have a matching ``visit_<Node>``/``visit`` method; set
    #: to ``False`` on a processor that intentionally handles only some nodes.
    __require_visitor__ = True

    #: Set on a processor that wants only the ``on_*`` lifecycle hooks: it is
    #: kept out of dispatch entirely.
    __no_visitor__ = False

    __slots__ = ("ctx",)

    def __init__(self, ctx):
        self.ctx = ctx

    def check_user_defined(self, type):
        if type is None:
            return False

        if type.is_user_defined:
            return True

        return False
