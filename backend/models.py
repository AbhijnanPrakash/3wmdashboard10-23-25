"""
SQLAlchemy database models for GAAR Intelligence Platform
"""
from datetime import datetime
from sqlalchemy import (
    Boolean, Column, Integer, String, Float, Text, 
    DateTime, ForeignKey, JSON, UniqueConstraint
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()


class Engine(Base):
    __tablename__ = "engines"
    
    id = Column(Integer, primary_key=True)
    name = Column(String(50), nullable=False, unique=True)  # chatgpt, gemini, perplexity, claude, copilot
    region = Column(String(50), nullable=True)
    
    answers = relationship("Answer", back_populates="engine")


class Prompt(Base):
    __tablename__ = "prompts"
    
    id = Column(Integer, primary_key=True)
    topic = Column(String(200), nullable=False)
    prompt_text = Column(Text, nullable=False)
    priority = Column(Integer, default=5)  # 1-10 scale
    active = Column(Boolean, default=True)
    category = Column(String(50), nullable=True)  # brand_specific, comparison, industry, feature
    metadata = Column(JSON, nullable=True)  # Additional context (BIP, generated_from, etc.)
    
    answers = relationship("Answer", back_populates="prompt")


class Brand(Base):
    __tablename__ = "brands"
    
    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False, unique=True)
    canonical_domain = Column(String(500), nullable=True)
    is_client = Column(Boolean, default=False)
    
    mentions = relationship("Mention", back_populates="brand")
    social_mentions = relationship("SocialMention", back_populates="brand")


class Answer(Base):
    __tablename__ = "answers"
    
    id = Column(Integer, primary_key=True)
    engine_id = Column(Integer, ForeignKey("engines.id"), nullable=False)
    prompt_id = Column(Integer, ForeignKey("prompts.id"), nullable=False)
    answer_text = Column(Text, nullable=False)
    captured_at = Column(DateTime, default=datetime.utcnow)
    
    engine = relationship("Engine", back_populates="answers")
    prompt = relationship("Prompt", back_populates="answers")
    analysis = relationship("Analysis", back_populates="answer", uselist=False)
    mentions = relationship("Mention", back_populates="answer")


class Analysis(Base):
    __tablename__ = "analysis"
    
    id = Column(Integer, primary_key=True)
    answer_id = Column(Integer, ForeignKey("answers.id"), nullable=False, unique=True)
    
    sentiment_score = Column(Float, nullable=False)  # -1 to 1
    sentiment_label = Column(String(20), nullable=False)  # negative/neutral/positive
    sentiment_rationale = Column(Text, nullable=True)
    
    misrep_flag = Column(Boolean, default=False)
    misrep_notes = Column(Text, nullable=True)
    
    analyzed_at = Column(DateTime, default=datetime.utcnow)
    
    answer = relationship("Answer", back_populates="analysis")


class Mention(Base):
    __tablename__ = "mentions"
    
    id = Column(Integer, primary_key=True)
    answer_id = Column(Integer, ForeignKey("answers.id"), nullable=False)
    brand_id = Column(Integer, ForeignKey("brands.id"), nullable=False)
    
    mention_type = Column(String(20), nullable=False)  # direct/implicit
    confidence = Column(Float, default=1.0)  # 0 to 1
    position = Column(Integer, nullable=True)  # rank/order if extractable
    
    answer = relationship("Answer", back_populates="mentions")
    brand = relationship("Brand", back_populates="mentions")
    
    __table_args__ = (
        UniqueConstraint('answer_id', 'brand_id', name='_answer_brand_uc'),
    )


class TrendsCache(Base):
    __tablename__ = "trends_cache"
    
    id = Column(Integer, primary_key=True)
    metric = Column(String(100), nullable=False)  # sentiment_avg, sov_share, etc.
    scope = Column(JSON, nullable=False)  # {brand_id: X, engine_id: Y, ...}
    value = Column(Float, nullable=False)
    window_start = Column(DateTime, nullable=False)
    window_end = Column(DateTime, nullable=False)
    computed_at = Column(DateTime, default=datetime.utcnow)


class Alert(Base):
    __tablename__ = "alerts"
    
    id = Column(Integer, primary_key=True)
    alert_type = Column(String(50), nullable=False)  # sov_drop, sentiment_dip, visibility_gap, misrep
    payload = Column(JSON, nullable=False)  # {brand, engine, delta, ...}
    created_at = Column(DateTime, default=datetime.utcnow)
    resolved = Column(Boolean, default=False)
    resolved_at = Column(DateTime, nullable=True)


class SocialMention(Base):
    """Social media mentions from Reddit, Google Places, etc."""
    __tablename__ = "social_mentions"
    
    id = Column(Integer, primary_key=True)
    brand_id = Column(Integer, ForeignKey("brands.id"), nullable=False)
    platform = Column(String(50), nullable=False)  # reddit, gplaces, twitter, etc.
    source_id = Column(String(200), nullable=True)  # platform-specific ID
    text = Column(Text, nullable=False)
    url = Column(String(1000), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    meta = Column(JSON, nullable=True)  # platform-specific metadata (score, rating, author, etc.)
    
    brand = relationship("Brand", back_populates="social_mentions")
