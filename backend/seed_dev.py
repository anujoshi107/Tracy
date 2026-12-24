from sqlalchemy import select

from app.database import SessionLocal
from app.models import User, KnowledgeBase


def seed_development_context():

    db = SessionLocal()

    try:
        # Check whether development user already exists

        user = db.scalar(
            select(User).where(
                User.auth_id == "tracy-local-dev"
            )
        )

        # Create user if not found

        if user is None:
            user = User(
                auth_id="tracy-local-dev",
                email="tracy-dev@example.invalid"
            )

            db.add(user)
            db.flush()

        # Check whether knowledge base already exists

        knowledge_base = db.scalar(
            select(KnowledgeBase).where(
                KnowledgeBase.user_id == user.id,
                KnowledgeBase.name == "Development Knowledge Base"
            )
        )

        # Create knowledge base if not found

        if knowledge_base is None:
            knowledge_base = KnowledgeBase(
                user_id=user.id,
                name="Development Knowledge Base",
                description="Temporary knowledge base for testing Tracy"
            )

            db.add(knowledge_base)
            db.flush()

        user_id = str(user.id)
        knowledge_base_id = str(knowledge_base.id)

        db.commit()

        print("Development setup completed successfully")
        print(f"DEV_USER_ID={user_id}")
        print(f"DEV_KNOWLEDGE_BASE_ID={knowledge_base_id}")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_development_context()