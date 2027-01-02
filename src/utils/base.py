import pydantic
from typing import ClassVar, Generic, Iterator, TypeVar, List, Optional, get_origin, get_type_hints, Type

T = TypeVar('T', bound="BaseModel")


class BaseModel(pydantic.BaseModel):
    @classmethod
    def doc_schema(cls):
        return {'application/json': cls.model_json_schema(ref_template="#/components/schemas/{model}")}


def optional_model(name: str, base: type[BaseModel]) -> type[BaseModel]:
    annotations = get_type_hints(base)
    optional_fields = {
        k: (Optional[v], None)
        for k, v in annotations.items()
        if k != 'model_config' and get_origin(v) is not ClassVar
    }
    return pydantic.create_model(name, **optional_fields, __base__=BaseModel)


class BaseList(pydantic.RootModel[List[T]], Generic[T]):
    root: List[T]

    def __iter__(self) -> Iterator[T]:
        return iter(self.root)

    def __getitem__(self, item) -> T:
        return self.root[item]

    def __len__(self) -> int:
        return len(self.root)

    @classmethod
    def doc_schema(cls):
        return {'application/json': cls.model_json_schema(ref_template="#/components/schemas/{model}")}
