"""Messages between project managers and sellers (feature 3.2).

A conversation belongs to one project and one seller. Starting another about the same
pair continues the existing one.
"""
from flask import Blueprint, g, jsonify
from sqlalchemy import func, select, update
from sqlalchemy import insert
from sqlalchemy.orm import joinedload

from . import ApiError
from .auth import require_role
from .models import (
    Conversation,
    Message,
    Product,
    Project,
    Requirement,
    RequirementItem,
    Seller,
    db,
    local_iso,
    now,
)
from .projects import get_open_project
from .validation import read_message, read_new_conversation

bp = Blueprint("messages", __name__, url_prefix="/api/conversations")
HISTORY_LIMIT = 200


def mine():
    """Limits a conversation query to those the signed-in user takes part in."""
    if g.user.is_seller:
        return Conversation.seller_id == g.user.seller.id
    return Conversation.project.has(Project.owner_id == g.user.id)


def get_conversation(conversation_id):
    conversation = db.session.scalar(
        select(Conversation).where(Conversation.id == conversation_id, mine())
    )
    if conversation is None:
        raise ApiError("Conversation not found.", 404)
    return conversation


def message_json(message):
    return {
        "id": message.id,
        "body": message.body,
        "at": local_iso(message.sent_at),
        "mine": message.sender_id == g.user.id,
    }


def add_message(conversation, body):
    message = Message(conversation_id=conversation.id, sender_id=g.user.id, body=body, sent_at=now())
    conversation.updated_at = message.sent_at
    db.session.add(message)
    db.session.commit()
    return message


@bp.get("")
@require_role()
def list_conversations():
    conversations = db.session.scalars(
        select(Conversation)
        .where(mine())
        .options(
            joinedload(Conversation.project).joinedload(Project.owner),
            joinedload(Conversation.seller),
        )
        .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
    ).all()
    ids = [conversation.id for conversation in conversations]
    last = {
        message.conversation_id: message
        for message in db.session.scalars(
            select(Message).where(
                Message.id.in_(
                    select(func.max(Message.id))
                    .where(Message.conversation_id.in_(ids))
                    .group_by(Message.conversation_id)
                )
            )
        )
    }
    unread = dict(
        db.session.execute(
            select(Message.conversation_id, func.count())
            .where(
                Message.conversation_id.in_(ids),
                Message.sender_id != g.user.id,
                Message.read_at.is_(None),
            )
            .group_by(Message.conversation_id)
        ).all()
    )
    return jsonify(
        [
            {
                "id": c.id,
                "with": c.project.owner.name if g.user.is_seller else c.seller.shop_name,
                "sellerId": c.seller_id,
                "project": c.project.name,
                "projectId": None if g.user.is_seller else c.project.code,
                "topic": c.topic,
                "last": message_json(last[c.id]) if c.id in last else None,
                "unread": unread.get(c.id, 0),
            }
            for c in conversations
        ]
    )


def target_for_seller(values):
    """A seller starts from an open requirement that has items they supply."""
    requirement = db.session.scalar(
        select(Requirement).where(
            Requirement.id == values["requirement_id"],
            Requirement.status == "open",
            Requirement.items.any(RequirementItem.category == g.user.account_type),
        )
    )
    if requirement is None:
        raise ApiError("This requirement is no longer open.", 404)
    return requirement.project_id, g.user.seller.id, f"Requirement: {requirement.title}"


def target_for_manager(values):
    """A project manager starts from a product or a seller, for one of their open projects."""
    project = get_open_project(values["project_code"])
    if values["product_id"] is not None:
        product = db.session.get(Product, values["product_id"])
        if product is None:
            raise ApiError("This product is no longer listed.", 404)
        return project.id, product.seller_id, f"Product: {product.name}"
    seller = db.session.get(Seller, values["seller_id"])
    if seller is None:
        raise ApiError("Seller not found.", 404)
    return project.id, seller.id, "Seller profile"


@bp.post("")
@require_role()
def start_conversation():
    values = read_new_conversation(g.user.is_seller)
    find_target = target_for_seller if g.user.is_seller else target_for_manager
    project_id, seller_id, topic = find_target(values)
    # Two people starting at the same moment end up in the same conversation.
    statement = insert(Conversation).values(
        project_id=project_id,
        seller_id=seller_id,
        topic=topic,
        updated_at=now(),
    )
    dialect = db.session.get_bind().dialect.name
    if dialect == "postgresql":
        from sqlalchemy.dialects.postgresql import insert as postgresql_insert
        statement = postgresql_insert(Conversation).values(
            project_id=project_id,
            seller_id=seller_id,
            topic=topic,
            updated_at=now(),
        ).on_conflict_do_nothing(index_elements=["project_id", "seller_id"])
    elif dialect == "sqlite":
        from sqlalchemy.dialects.sqlite import insert as sqlite_insert
        statement = sqlite_insert(Conversation).values(
            project_id=project_id,
            seller_id=seller_id,
            topic=topic,
            updated_at=now(),
        ).on_conflict_do_nothing(index_elements=["project_id", "seller_id"])
    db.session.execute(statement)
    conversation = db.session.scalar(
        select(Conversation).where(
            Conversation.project_id == project_id, Conversation.seller_id == seller_id
        )
    )
    conversation.topic = topic
    add_message(conversation, values["body"])
    return jsonify(id=conversation.id), 201


@bp.get("/<int:conversation_id>/messages")
@require_role()
def list_messages(conversation_id):
    conversation = get_conversation(conversation_id)
    latest = db.session.scalars(
        select(Message)
        .where(Message.conversation_id == conversation.id)
        .order_by(Message.id.desc())
        .limit(HISTORY_LIMIT)
    ).all()
    return jsonify([message_json(message) for message in reversed(latest)])


@bp.post("/<int:conversation_id>/messages")
@require_role()
def send_message(conversation_id):
    body = read_message()
    return jsonify(message_json(add_message(get_conversation(conversation_id), body))), 201


@bp.post("/<int:conversation_id>/read")
@require_role()
def mark_read(conversation_id):
    conversation = get_conversation(conversation_id)
    db.session.execute(
        update(Message)
        .where(
            Message.conversation_id == conversation.id,
            Message.sender_id != g.user.id,
            Message.read_at.is_(None),
        )
        .values(read_at=now())
    )
    db.session.commit()
    return "", 204
