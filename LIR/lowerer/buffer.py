from dataclasses import dataclass, field as dc_field

from ..lirs import Instruction


@dataclass(slots=True)
class InstructionBuffer:
    instructions: list[Instruction] = dc_field(default_factory=list)

    def append(self, instruction: Instruction) -> None:
        self.instructions.append(instruction)

    def extend(self, instructions: list[Instruction]) -> None:
        self.instructions.extend(instructions)

    def __bool__(self) -> bool:
        return bool(self.instructions)

    def __len__(self) -> int:
        return len(self.instructions)
