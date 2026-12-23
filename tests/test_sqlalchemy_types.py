import graphene
import pytest

from sqlalchemy import BigInteger, Boolean, Column, DateTime, Enum, Float, ForeignKey, Integer, String
from sqlalchemy.orm import declarative_base, relationship

from core.sqlalchemy_types import ModelObjectType

Base = declarative_base()

class Author(Base):
    __tablename__ = 'authors'
    id = Column(Integer, primary_key=True)
    name = Column(String(20), nullable=False)
    secret = Column(String(20))
    born = Column(DateTime)
    active = Column(Boolean)
    secret_books = relationship('Book', viewonly=True)
    notes = relationship('Note')
    books = relationship('Book', back_populates='author')

class Book(Base):
    __tablename__ = 'books'
    id = Column(Integer, primary_key=True)
    pages = Column(Integer)
    author_id = Column(Integer, ForeignKey('authors.id'))
    author = relationship('Author', back_populates='books')

class Note(Base):
    __tablename__ = 'notes'
    id = Column(Integer, primary_key=True)
    author_id = Column(Integer, ForeignKey('authors.id'))

class AuthorObject(ModelObjectType):
    class Meta:
        model = Author
        exclude_fields = ('secret', 'secret_books')

    def resolve_name(self, info):
        return self.name.upper()

class BookObject(ModelObjectType):
    class Meta:
        model = Book

class Query(graphene.ObjectType):
    author = graphene.Field(AuthorObject)

    def resolve_author(self, info):
        author = Author(id=1, name='Ann', secret='hidden')
        author.books = [Book(id=2, pages=30), Book(id=3)]
        return author

schema = graphene.Schema(query=Query)

# Note has no object type, so the field notes is left out.
def test_fields_of_a_model():
    printed = str(schema)

    assert 'type AuthorObject {\n  id: ID!\n  name: String!\n  born: DateTime\n  active: Boolean\n  books: [BookObject]\n}' in printed
    assert 'type BookObject {\n  id: ID!\n  pages: Int\n  authorId: Int\n  author: AuthorObject\n}' in printed

def test_values_of_a_model():
    result = schema.execute('{ author { id name born books { id pages author { name } } } }')

    assert result.errors is None
    assert result.data == {'author': {
        'id': '1', 'name': 'ANN', 'born': None,
        'books': [
            {'id': '2', 'pages': 30, 'author': {'name': 'ANN'}},
            {'id': '3', 'pages': None, 'author': {'name': 'ANN'}},
        ],
    }}

def test_excluded_field_is_refused():
    result = schema.execute('{ author { secret } }')

    assert 'Cannot query field "secret"' in str(result.errors[0])

@pytest.mark.parametrize('column_type', [Float(), BigInteger(), Enum('a', 'b')])
def test_unknown_column_type_is_an_error(column_type):
    base = declarative_base()

    class Price(base):
        __tablename__ = 'prices'
        id = Column(Integer, primary_key=True)
        amount = Column(column_type)

    with pytest.raises(TypeError, match='No GraphQL type for column prices.amount'):
        class PriceObject(ModelObjectType):
            class Meta:
                model = Price
