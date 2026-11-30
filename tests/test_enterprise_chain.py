"""Release and offline handoff checks shared by the engineer and the recipient."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from ras_workflow import common, delivery_pair, site_delivery

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import deployment
import field_qualification
import release_check
import software_release


class EnterpriseChainTests(unittest.TestCase):
    def test_detached_inventory_checks_size_members_and_total(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            member = root/'GIS_Project.qgz.test'
            member.write_bytes(b'map')
            entry = dict(path=member.name, size_bytes=3, sha256=common.sha(member))
            manifest = dict(schema_version=site_delivery.SCHEMA, files=[entry], total_bytes=3)
            path = root/'PACKAGE_MANIFEST.json'
            common.save(path, manifest)
            self.assertEqual(site_delivery.verify_folder(root)['files'], 1)
            common.save(path, dict(manifest, total_bytes=4))
            with self.assertRaisesRegex(ValueError,'byte total'):
                delivery_pair.check(root,root)
            common.save(path, manifest)
            extra = root/'old'
            extra.mkdir()
            (extra/path.name).write_text('{}')
            with self.assertRaisesRegex(ValueError,'old/package_manifest.json'):
                delivery_pair.check(root,root)
            member.unlink()
            with self.assertRaisesRegex(ValueError,member.name):
                delivery_pair.check(root,root)

    def test_managed_rollout_enforces_qualification_before_installing_or_binding(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            paths = [root/name for name in ('previous','candidate','control','archive','release','key','python','qgis','converter','runtime')]
            with patch.object(software_release,'verify',side_effect=ValueError('no qualification')) as verify:
                for existing in (False,True):
                    if existing: paths[1].mkdir()
                    with self.assertRaisesRegex(ValueError,'no qualification'):
                        deployment.rollout(*paths,require_qualification=True)
                    verify.assert_called_with(paths[4],paths[5],True)
                    self.assertFalse(paths[2].exists())
            self.assertFalse(paths[3].exists())

    def test_missing_baselines_are_listed_before_software_or_native_jobs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            args = argparse.Namespace(edition_fixtures=root/'editions.json',midway_fixture=root/'originals.json')
            with patch.object(release_check,'REPO',root), patch.object(field_qualification,'inputs'), \
                 patch.object(field_qualification,'commit',return_value='revision'), patch.object(release_check,'run_ready') as jobs:
                self.assertEqual(release_check.run(args),1)
                jobs.assert_not_called()
            record = common.read(next(root.rglob('release.json')))
            self.assertEqual(record['started_jobs'],0)
            self.assertEqual([record[k]['status'] for k in ('midway','edition_handoff')],['REQUIRED','REQUIRED'])

    def test_timeout_and_launch_failure_have_durable_receipts(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            args = argparse.Namespace(p2=False,qualification_commit='abc',cohort=None,project=[],packet=None,
                                      fresh_benchmark=False,midway_fixture=None)
            with patch.object(release_check.shutil,'which',return_value='node'), \
                 patch.object(subprocess,'run',side_effect=[subprocess.TimeoutExpired('python',600),OSError('cannot launch')]):
                self.assertEqual(release_check.run_checks(args,root),1)
            record = common.read(root/'release.json')
            self.assertEqual(record['status'],'NEEDS_ATTENTION')
            for name in ('python','page'):
                self.assertTrue((root/record['tests'][name]['log']).exists())
                self.assertIsNone(record['tests'][name]['code'])
                self.assertIn('error',record['tests'][name])
