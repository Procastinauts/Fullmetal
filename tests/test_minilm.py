"""Real MiniLM integration tests; requires python setup_minilm.py."""
import tempfile,unittest,json
from datetime import date,timedelta
from pathlib import Path
from service import Service
from orbit.intelligence.predictors.minilm import BUNDLE,LABELS

@unittest.skipUnless((BUNDLE/'manifest.json').exists(),'Run python setup_minilm.py first')
class MiniLMIntegration(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();cls.service=Service(Path(cls.tmp.name)/'test.sqlite');cls.service.train()
 @classmethod
 def tearDownClass(cls):cls.tmp.cleanup()
 def test_confirmed_labels_and_matching_bundle(self):
  self.assertEqual(LABELS,{0:'Meeting',1:'Reading',2:'Study',3:'Work'})
  m=self.service.text.manifest
  self.assertEqual(m['embedding_dimensions'],384)
  self.assertEqual(m['unique_descriptions'],m['evaluation']['train_descriptions']+m['evaluation']['test_descriptions'])
 def test_real_predictions_reach_calendar_plan(self):
  start=date.today()+timedelta(days=1)
  t={'id':'minilm-test','description':'Read a research paper and summarise the findings','owner':'preethi','status':'todo','due':(start+timedelta(days=7)).isoformat(),'duration':60,'sleepHours':7,'urgency':5,'lifeContext':'Normal'}
  self.service.save(t)
  result=self.service.plan({'start':start.isoformat()})
  self.assertTrue(result['sessions']);p=result['predictions'][0]
  self.assertEqual(p['source'],'MiniLM (experimental)')
  self.assertIn(p['taskType'],LABELS.values());self.assertTrue(1<=p['difficulty']<=10)
  self.assertTrue(all(s['taskId']==t['id'] for s in result['sessions']))
  json.dumps(result,allow_nan=False)
 def test_public_intelligence_delay_uses_known_categories(self):
  import math
  from orbit.shared.schemas import Task
  from orbit.intelligence.service import Attributes, Intelligence
  task=Task(name='Read a research paper',est_mins=60,deadline=date.today()+timedelta(days=2),start=date.today(),sleep=7)
  for code,name in LABELS.items():
   result=self.service.intelligence.predict(task,Attributes(code,4))
   self.assertTrue(math.isfinite(result.minutes))
   self.assertGreaterEqual(result.minutes,5)
   self.assertEqual(Intelligence._category_code(name),code)
   self.assertEqual(Intelligence._category_code(code),code)
  with self.assertRaises(ValueError):Intelligence._category_code(9)
 def test_empty_description_rejected(self):
  with self.assertRaises(ValueError):self.service.text.predict('   ')
if __name__=='__main__':unittest.main()
