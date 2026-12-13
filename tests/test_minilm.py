"""Real MiniLM integration tests; requires python -m mark1.setup_minilm."""
import tempfile,unittest,json
from datetime import date,timedelta
from pathlib import Path
from service import Service
from mark1.src.predictors.minilm import BUNDLE,LABELS

@unittest.skipUnless((BUNDLE/'manifest.json').exists(),'Run python -m mark1.setup_minilm first')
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
 def test_empty_description_rejected(self):
  with self.assertRaises(ValueError):self.service.text.predict('   ')
if __name__=='__main__':unittest.main()
