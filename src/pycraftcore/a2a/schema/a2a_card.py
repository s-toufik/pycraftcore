from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class A2aSkill:
    id: str
    name: str
    description: str
    tags: tuple[str, ...] = ()
    examples: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class A2aCard:
    name: str
    description: str
    skills: tuple[A2aSkill, ...] = ()
