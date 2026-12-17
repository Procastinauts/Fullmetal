from datetime import date,timedelta
import hashlib
import pickle
import logging
import pandas as pd
import pytest
from intelligence.globs import trainer
from intelligence.service import Intelligence,Attributes
from shared.schemas import Task
from paths import SAMPLE_CSV

def test_train_approve_predict_round_trip(intelligence):
    task=Task(name='Report',desc='Write a detailed report on AI findings',urg=5,sleep=7,est_mins=60,deadline=date.today()+timedelta(days=5),start=date.today())
    guess=intelligence.suggest(task.desc)
    filled=intelligence.fill(task,Attributes('Reading',3))
    assert filled.task_type=='Reading' and filled.difficulty==3
    assert intelligence.predict(filled).minutes>=5
    loaded=Intelligence(embedder=intelligence.embedder)
    assert loaded.suggest(task.desc)==guess
    assert loaded.predict(filled).minutes==intelligence.predict(filled).minutes
    live=trainer.artifact_path('difficulty');before=live.read_bytes()
    report=intelligence.recalibrate('difficulty',SAMPLE_CSV)
    assert live.read_bytes()==before and report.candidate.exists()
    intelligence.approve(report)
    assert not report.candidate.exists() and live.with_name(live.name+'.bak').exists()

def test_refuse_legacy_and_tampered_candidate(intelligence):
    report=intelligence.recalibrate('difficulty',SAMPLE_CSV)
    before=trainer.artifact_path('difficulty').read_bytes()
    report.candidate.write_bytes(b'changed')
    with pytest.raises(ValueError,match='changed'):intelligence.approve(report)
    assert trainer.artifact_path('difficulty').read_bytes()==before
    old=trainer.artifact_path('task_type');old.write_bytes(pickle.dumps({'old':True}))
    with pytest.raises(RuntimeError,match='legacy'):trainer.load_artifact(old)

def test_warn_unseen_once(intelligence,caplog):
    df=pd.read_csv(SAMPLE_CSV).head(1).copy();df['TaskType']='Unseen type'
    with caplog.at_level(logging.WARNING):
        intelligence.delay_model.predict(df);intelligence.delay_model.predict(df)
    assert sum('Unseen type' in r.message for r in caplog.records)==1

def test_stale_approval_rejected(intelligence):
    first=intelligence.recalibrate('difficulty',SAMPLE_CSV)
    second=intelligence.recalibrate('difficulty',SAMPLE_CSV)
    # Changing the live version invalidates previously evaluated reports.
    trainer.artifact_path('difficulty').write_bytes(trainer.artifact_path('difficulty').read_bytes()+b' ')
    with pytest.raises(ValueError,match='Live model changed'):intelligence.approve(second)
