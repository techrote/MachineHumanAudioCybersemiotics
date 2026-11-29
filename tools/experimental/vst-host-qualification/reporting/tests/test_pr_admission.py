"""Pure admission regressions; no network or host application is exercised."""
import importlib.util
from pathlib import Path
import unittest

SPEC=importlib.util.spec_from_file_location("pr_admission",Path(__file__).resolve().parents[1]/"pr_admission.py")
MODULE=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
HEAD="a"*40
BEFORE="b"*40
BLOB="c"*40

def event():
    return {"action":"synchronize","before":BEFORE,"after":HEAD,
            "repository":{"full_name":MODULE.REPOSITORY,"id":MODULE.REPOSITORY_ID},
            "pull_request":{"head":{"sha":HEAD,"repo":{"full_name":MODULE.REPOSITORY}},
                            "base":{"sha":"d"*40,"repo":{"full_name":MODULE.REPOSITORY}}}}

class AdmissionTests(unittest.TestCase):
    def test_same_fixed_blobs_skip_an_accumulated_pr_diff(self):
        values={path:BLOB for path in MODULE.WATCHED["hosts"]}
        self.assertFalse(MODULE.decide("hosts",values,values)["run"])

    def test_changed_request_blob_admits_only_that_change(self):
        previous={path:BLOB for path in MODULE.WATCHED["hosts"]}
        current=previous.copy();current[MODULE.WATCHED["hosts"][0]]="e"*40
        result=MODULE.decide("hosts",previous,current)
        self.assertTrue(result["run"])
        self.assertEqual(result["changed_paths"],[MODULE.WATCHED["hosts"][0]])

    def test_absent_prior_file_is_an_explicit_addition(self):
        previous={path:None for path in MODULE.WATCHED["inspection"]}
        current={path:BLOB for path in MODULE.WATCHED["inspection"]}
        self.assertTrue(MODULE.decide("inspection",previous,current)["run"])

    def test_missing_current_file_is_not_permission_to_launch(self):
        previous={path:BLOB for path in MODULE.WATCHED["hosts"]}
        current=previous.copy();current[MODULE.WATCHED["hosts"][0]]=None
        with self.assertRaisesRegex(ValueError,"current watched file missing"):
            MODULE.decide("hosts",previous,current)

    def test_synchronize_requires_actual_valid_before(self):
        for invalid in (None,"","0"*40,"short","A"*40,False):
            value=event();value["before"]=invalid
            with self.assertRaisesRegex(ValueError,"previous-head evidence"):
                MODULE.comparison_heads(value,HEAD)

    def test_malformed_after_or_checkout_never_falls_back_to_base(self):
        value=event();value["after"]="e"*40
        with self.assertRaisesRegex(ValueError,"after SHA"):
            MODULE.comparison_heads(value,HEAD)
        with self.assertRaisesRegex(ValueError,"immutable checkout"):
            MODULE.comparison_heads(event(),"f"*40)

    def test_opened_uses_only_its_explicit_valid_base(self):
        value=event();value["action"]="opened";value.pop("before");value.pop("after")
        result=MODULE.comparison_heads(value,HEAD)
        self.assertEqual(result["before"],"d"*40)
        self.assertEqual(result["comparison_basis"],"explicit-initial-pr-base-to-head")
        value["pull_request"]["base"].pop("sha")
        with self.assertRaisesRegex(ValueError,"valid base"):
            MODULE.comparison_heads(value,HEAD)

    def test_profile_inventory_cannot_be_extended_by_request(self):
        values={path:BLOB for path in MODULE.WATCHED["hosts"]}
        extra=values.copy();extra["unrelated.txt"]=BLOB
        with self.assertRaisesRegex(ValueError,"inventory"):
            MODULE.decide("hosts",values,extra)

    def test_git_object_routes_stay_in_the_read_only_git_namespace(self):
        api=MODULE.GitHubTrees.__new__(MODULE.GitHubTrees)
        api.trees={}
        paths=[]
        def get(path):
            paths.append(path)
            if path == "/git/commits/"+HEAD:
                return {"sha":HEAD,"tree":{"sha":BEFORE}}
            if path == "/git/trees/"+BEFORE:
                return {"sha":BEFORE,"truncated":False,"tree":[]}
            raise AssertionError("unexpected Git object route")
        api.get=get
        self.assertEqual(api.commit_tree(HEAD),BEFORE)
        self.assertEqual(api.tree(BEFORE),[])
        self.assertEqual(paths,["/git/commits/"+HEAD,"/git/trees/"+BEFORE])

    def test_foreign_repository_is_refused(self):
        value=event();value["pull_request"]["head"]["repo"]["full_name"]="elsewhere/fork"
        with self.assertRaisesRegex(ValueError,"repository differs"):
            MODULE.comparison_heads(value,HEAD)

if __name__=="__main__":
    unittest.main()
