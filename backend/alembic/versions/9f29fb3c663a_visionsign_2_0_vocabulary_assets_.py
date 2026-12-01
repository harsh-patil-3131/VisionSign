"""visionsign 2.0 vocabulary assets communication admin

Revision ID: 9f29fb3c663a
Revises: 8bc4254a2a1f
Create Date: 2026-11-29 13:01:34.260459

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9f29fb3c663a'
down_revision: Union[str, Sequence[str], None] = '8bc4254a2a1f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _lesson_fk() -> tuple[str, dict | None]:
    if op.get_bind().dialect.name == "sqlite":
        return "fk_signs_lesson_id_lessons", {"fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s"}
    return "signs_lesson_id_fkey", None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('categories',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('slug', sa.String(length=60), nullable=False),
    sa.Column('name', sa.String(length=80), nullable=False),
    sa.Column('description', sa.Text(), nullable=False),
    sa.Column('order', sa.Integer(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('categories', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_categories_slug'), ['slug'], unique=True)

    op.create_table('quick_phrases',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=True),
    sa.Column('text', sa.String(length=200), nullable=False),
    sa.Column('order', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('quick_phrases', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_quick_phrases_user_id'), ['user_id'], unique=False)

    op.create_table('translation_history',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('direction', sa.String(length=20), nullable=False),
    sa.Column('input_text', sa.Text(), nullable=False),
    sa.Column('output_text', sa.Text(), nullable=False),
    sa.Column('details', sa.JSON(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('translation_history', schema=None) as batch_op:
        batch_op.create_index('ix_history_user_created', ['user_id', 'created_at'], unique=False)

    op.create_table('favorites',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('sign_id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['sign_id'], ['signs.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('user_id', 'sign_id', name='uq_favorite_user_sign')
    )
    with op.batch_alter_table('favorites', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_favorites_user_id'), ['user_id'], unique=False)

    op.create_table('sign_assets',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('sign_id', sa.Integer(), nullable=False),
    sa.Column('kind', sa.String(length=10), nullable=False),
    sa.Column('filename', sa.String(length=200), nullable=False),
    sa.Column('original_name', sa.String(length=200), nullable=False),
    sa.Column('mime_type', sa.String(length=80), nullable=False),
    sa.Column('size_bytes', sa.Integer(), nullable=False),
    sa.Column('source', sa.String(length=200), nullable=False),
    sa.Column('license', sa.String(length=80), nullable=False),
    sa.Column('created_by', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['sign_id'], ['signs.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('filename')
    )
    with op.batch_alter_table('sign_assets', schema=None) as batch_op:
        batch_op.create_index('ix_asset_sign_kind', ['sign_id', 'kind'], unique=False)

    # The original lesson FK was created without a name. SQLite (batch mode) reflects it under the naming
    # convention below; PostgreSQL auto-named it "signs_lesson_id_fkey".
    old_fk, conv = _lesson_fk()
    with op.batch_alter_table('signs', schema=None, naming_convention=conv) as batch_op:
        batch_op.add_column(sa.Column('category_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('kind', sa.String(length=10), server_default='word', nullable=False))
        batch_op.add_column(sa.Column('aliases', sa.Text(), server_default='', nullable=False))
        batch_op.add_column(sa.Column('verified', sa.Boolean(), server_default='0', nullable=False))
        batch_op.add_column(sa.Column('recognition_supported', sa.Boolean(), server_default='0', nullable=False))
        batch_op.add_column(sa.Column('source', sa.String(length=200), server_default='VisionSign project team', nullable=False))
        batch_op.add_column(sa.Column('content_license', sa.String(length=80), server_default='Project-authored', nullable=False))
        batch_op.add_column(sa.Column('updated_at', sa.DateTime(), nullable=True))
        batch_op.alter_column('lesson_id', existing_type=sa.INTEGER(), nullable=True)
        batch_op.create_index('ix_signs_category_kind', ['category_id', 'kind'], unique=False)
        batch_op.drop_constraint(old_fk, type_='foreignkey')
        batch_op.create_foreign_key('fk_signs_category_id_categories', 'categories', ['category_id'], ['id'], ondelete='SET NULL')
        batch_op.create_foreign_key('fk_signs_lesson_id_lessons_v2', 'lessons', ['lesson_id'], ['id'], ondelete='SET NULL')

    # Data: the 15 roadmap signs of version 1 are the signs the recogniser was built for.
    op.execute(sa.text("UPDATE signs SET recognition_supported = :t WHERE lesson_id IS NOT NULL").bindparams(t=True))

    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(sa.Column('role', sa.String(length=20), server_default='learner', nullable=False))



def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_column('role')

    # Vocabulary entries that are not part of a lesson cannot exist in the version 1 schema.
    op.execute(sa.text("DELETE FROM signs WHERE lesson_id IS NULL"))
    with op.batch_alter_table('signs', schema=None) as batch_op:
        batch_op.drop_constraint('fk_signs_lesson_id_lessons_v2', type_='foreignkey')
        batch_op.drop_constraint('fk_signs_category_id_categories', type_='foreignkey')
        batch_op.create_foreign_key('fk_signs_lesson_id_lessons', 'lessons', ['lesson_id'], ['id'], ondelete='CASCADE')
        batch_op.drop_index('ix_signs_category_kind')
        batch_op.alter_column('lesson_id', existing_type=sa.INTEGER(), nullable=False)
        batch_op.drop_column('updated_at')
        batch_op.drop_column('content_license')
        batch_op.drop_column('source')
        batch_op.drop_column('recognition_supported')
        batch_op.drop_column('verified')
        batch_op.drop_column('aliases')
        batch_op.drop_column('kind')
        batch_op.drop_column('category_id')

    with op.batch_alter_table('sign_assets', schema=None) as batch_op:
        batch_op.drop_index('ix_asset_sign_kind')

    op.drop_table('sign_assets')
    with op.batch_alter_table('favorites', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_favorites_user_id'))

    op.drop_table('favorites')
    with op.batch_alter_table('translation_history', schema=None) as batch_op:
        batch_op.drop_index('ix_history_user_created')

    op.drop_table('translation_history')
    with op.batch_alter_table('quick_phrases', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_quick_phrases_user_id'))

    op.drop_table('quick_phrases')
    with op.batch_alter_table('categories', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_categories_slug'))

    op.drop_table('categories')
