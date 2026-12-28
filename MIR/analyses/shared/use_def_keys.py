from dataclasses import dataclass, field
from utils.tree_utils import TreeReprMixin
from ...mirs import MIRNode, ExprMIR


@dataclass(slots=True, repr=False)
class DefinitionKey(TreeReprMixin):
    # ``None`` while a forward-referenced def has not been visited yet.
    declare: MIRNode | None
    uses: list[ExprMIR] = field(default_factory=list)

    @property
    def last_use(self):
        return self.uses[-1] if self.uses else None
