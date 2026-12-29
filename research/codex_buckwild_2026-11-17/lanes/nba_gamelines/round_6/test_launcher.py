import io, unittest
from unittest.mock import Mock, patch
import launcher

class LauncherTest(unittest.TestCase):
    def test_current_process_identity_has_boot_and_start(self):
        import os
        identity=launcher.identity(os.getpid())
        self.assertIsNotNone(identity)
        self.assertIn('boot',identity);self.assertIn('start_ticks',identity)
    def test_nonexistent_process_has_no_identity(self):
        self.assertIsNone(launcher.identity(999999999))
    def test_handoff_closes_descriptors_and_spawns_one_successor(self):
        log=[];fakeout=io.BytesIO()
        fakepath=Mock();fakepath.open.side_effect=[io.StringIO(),fakeout]
        fakeproc=Mock(pid=12345)
        with patch.object(launcher,'HERE',Mock(__truediv__=Mock(return_value=fakepath))), patch.object(launcher.fcntl,'flock'), patch.object(launcher,'event',side_effect=lambda state,**kw:log.append((state,kw))), patch.object(launcher.subprocess,'Popen',return_value=fakeproc) as spawn:
            self.assertEqual(launcher.run(block=0),0)
        self.assertEqual([x[0] for x in log],['start','handoff'])
        self.assertTrue(spawn.call_args.kwargs['close_fds'])
        self.assertTrue(spawn.call_args.kwargs['start_new_session'])
        self.assertEqual(log[-1][1]['successor_pid'],12345)
    def test_quota_stops_without_subprocess(self):
        log=[];fakepath=Mock();fakepath.open.return_value=io.StringIO()
        with patch.object(launcher,'HERE',Mock(__truediv__=Mock(return_value=fakepath))), patch.object(launcher.fcntl,'flock'), patch.object(launcher,'event',side_effect=lambda state,**kw:log.append(state)), patch.object(launcher,'usage',return_value=launcher.QUOTA),patch.object(launcher.subprocess,'Popen') as spawn:
            self.assertEqual(launcher.run(block=2),3)
        self.assertEqual(log,['start','quota_stop']);spawn.assert_not_called()

if __name__=='__main__': unittest.main()
