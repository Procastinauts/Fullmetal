import tempfile,unittest
from datetime import date,timedelta
from pathlib import Path
from service import Service
class IntegrationTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();cls.s=Service(Path(cls.tmp.name)/'tasks.db');cls.s.train(text_model="baseline")
 @classmethod
 def tearDownClass(cls): cls.tmp.cleanup()
 def setUp(self):
  for t in self.s.list_tasks(): self.s.delete(t['id'])
 def task(self,id='one',duration=90,days=5,owner='preethi'):
  return dict(id=id,description='Prepare the project report and review results',owner=owner,status='todo',due=(date.today()+timedelta(days=days)).isoformat(),duration=duration,sleepHours=7,urgency=5,lifeContext='Normal',stress=None)
 def test_end_to_end_and_no_overlap(self):
  for t in [self.task(),self.task('two',450),self.task('three',90,owner='clifford')]: self.s.save(t)
  result=self.s.plan({'start':(date.today()+timedelta(days=1)).isoformat()});self.assertTrue(result['sessions']);self.assertEqual(len(result['predictions']),3)
  self.assertTrue(all(1<=p['difficulty']<=10 for p in result['predictions']))
  for s in result['sessions']:
   task=next(t for t in self.s.list_tasks() if t['id']==s['taskId'])
   self.assertLessEqual(s['date'],task['due']);self.assertGreater(s['duration'],0)
  grouped={}
  for s in result['sessions']: grouped.setdefault((s['owner'],s['date']),[]).append(s)
  for values in grouped.values():
   end=0
   for s in sorted(values,key=lambda s:s['start']):
    h,m=map(int,s['start'].split(':'));start=h*60+m;self.assertGreaterEqual(start,end);end=start+s['duration']
   self.assertLessEqual(end,9*60+240)
 def test_empty_and_past_deadline(self):
  self.assertEqual(self.s.plan({'start':(date.today()+timedelta(days=1)).isoformat()})['sessions'],[])
  self.s.save(self.task(days=-1));result=self.s.plan({'start':(date.today()+timedelta(days=1)).isoformat()});self.assertEqual(len(result['unplaced']),1);self.assertEqual(result['sessions'],[])
 def test_capacity_and_owner(self):
  self.s.save(self.task(duration=240));self.s.save(self.task('other',owner='clifford'))
  result=self.s.plan({'start':(date.today()+timedelta(days=1)).isoformat(),'dailyMinutes':30,'owner':'preethi'});self.assertTrue(result['unplaced']);self.assertFalse(result['sessions'])
 def test_validation_and_persistence(self):
  with self.assertRaises(ValueError):self.s.save(self.task(duration=1441))
  self.s.save(self.task());self.assertEqual(len(Service(self.s.db_path).list_tasks()),1)
  with self.assertRaises(ValueError):self.s.plan({'dayStart':'23:00','dailyMinutes':240})
if __name__=='__main__':unittest.main()
