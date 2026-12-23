"""GraphQL object types built from SQLAlchemy models.

Covers what this application uses: plain columns, relationships and the
query of a model. An unknown column type is an error at start-up.
"""
import graphene

from graphene.types.objecttype import ObjectType, ObjectTypeOptions
from graphene.utils.get_unbound_function import get_unbound_function
from sqlalchemy import inspect, types

# The object type of each model, for the types of relationships.
_object_types = {}

# Exact types only: Enum and BigInteger, for example, derive from String and
# Integer, but need another GraphQL type.
_SCALARS = {
  types.String: graphene.String,
  types.DateTime: graphene.DateTime,
  types.Integer: graphene.Int,
  types.Boolean: graphene.Boolean,
}


def _scalar_for(column):
  if column.primary_key:
    return graphene.ID

  scalar = _SCALARS.get(type(column.type))
  if scalar is None:
    raise TypeError('No GraphQL type for column {}'.format(column))
  return scalar


def _resolver_for(object_type, name):
  custom = getattr(object_type, 'resolve_{}'.format(name), None)
  if custom:
    return get_unbound_function(custom)
  return lambda root, info: getattr(root, name, None)


def _column_field(object_type, name, column):
  return graphene.Field(
    _scalar_for(column),
    required=not column.nullable,
    resolver=_resolver_for(object_type, name)
  )


def _relationship_field(object_type, name, relationship):
  # Dynamic: the other model's type may not be declared yet.
  def field():
    target = _object_types.get(relationship.mapper.class_)
    if target is None:
      return None
    if relationship.uselist:
      target = graphene.List(target)
    return graphene.Field(target, resolver=_resolver_for(object_type, name))

  return graphene.Dynamic(field)


class ModelObjectTypeOptions(ObjectTypeOptions):
  model = None


class ModelObjectType(ObjectType):
  @classmethod
  def __init_subclass_with_meta__(cls, model=None, exclude_fields=(), **options):
    mapper = inspect(model)
    fields = {}

    for attribute in mapper.column_attrs:
      if attribute.key not in exclude_fields:
        fields[attribute.key] = _column_field(cls, attribute.key, attribute.columns[0])

    for relationship in mapper.relationships:
      if relationship.key not in exclude_fields:
        fields[relationship.key] = _relationship_field(cls, relationship.key, relationship)

    meta = ModelObjectTypeOptions(cls)
    meta.model = model
    meta.fields = fields

    super().__init_subclass_with_meta__(_meta=meta, **options)
    _object_types[model] = cls

  @classmethod
  def is_type_of(cls, root, info):
    return isinstance(root, (cls, cls._meta.model))

  @classmethod
  def get_query(cls, info):
    return cls._meta.model.query
