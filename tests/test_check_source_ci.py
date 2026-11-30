import os
import shutil
import subprocess
import tempfile
import json
import pytest
import logging
from check_source import CheckSource, CommandLineInterface

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures', 'packages')


@pytest.fixture
def checker():
    logger = logging.getLogger("test_check_source_ci")
    logger.setLevel(logging.DEBUG)
    bot = CheckSource(
        apiurl=None,
        logger=logger,
        scm_type="git",
        platform_type="GITEA"
    )
    bot.skip_add_reviews = True
    return bot


def test_package_source_parse_local_standard(checker):
    pkg_dir = os.path.join(FIXTURES, 'blowfish')
    info = checker.package_source_parse_local(pkg_dir, target_package='blowfish')
    assert info['name'] == 'blowfish'
    assert info['filename'] == 'blowfish.spec'
    assert info['version'] == '1'


def test_package_source_parse_local_broken_name(checker):
    pkg_dir = os.path.join(FIXTURES, 'blowfish-with-broken-name')
    info = checker.package_source_parse_local(pkg_dir, target_package='blowfish')
    assert info['name'] == 'suckfish'
    assert info['filename'] == 'blowfish.spec'


def test_package_source_parse_local_preinstallimage(checker):
    with tempfile.TemporaryDirectory() as tmpdir:
        with open(os.path.join(tmpdir, '_preinstallimage'), 'w') as f:
            f.write("image")
        info = checker.package_source_parse_local(tmpdir, target_package='mypkg')
        assert info['name'] == 'preinstallimage'
        assert info['filename'] == '_preinstallimage'


def test_package_source_parse_local_dockerfile(checker):
    with tempfile.TemporaryDirectory() as tmpdir:
        with open(os.path.join(tmpdir, 'Dockerfile'), 'w') as f:
            f.write("FROM opensuse/tumbleweed\n")
        info = checker.package_source_parse_local(tmpdir, target_package='my-container')
        assert info['name'] == 'my-container'
        assert info['filename'] == 'Dockerfile'


def test_package_source_parse_local_kiwi(checker):
    with tempfile.TemporaryDirectory() as tmpdir:
        with open(os.path.join(tmpdir, 'app.kiwi'), 'w') as f:
            f.write("<image/>\n")
        info = checker.package_source_parse_local(tmpdir, target_package='my-app')
        assert info['name'] == 'my-app'
        assert info['filename'] == 'app.kiwi'


def test_package_source_parse_local_with_macro(checker):
    with tempfile.TemporaryDirectory() as tmpdir:
        spec_content = (
            "# Copyright (c) 2026 SUSE LLC\n"
            "# This file is under MIT license\n"
            "%define pkgname my-macro-pkg\n"
            "Name: %{pkgname}\n"
            "Version: 2.0\n"
            "%changelog\n"
        )
        with open(os.path.join(tmpdir, 'my-macro-pkg.spec'), 'w') as f:
            f.write(spec_content)
        info = checker.package_source_parse_local(tmpdir, target_package='my-macro-pkg')
        assert info['name'] == 'my-macro-pkg'
        assert info['version'] == '2.0'


def test_check_package_sources_success(checker):
    with tempfile.TemporaryDirectory() as tmpdir:
        old_dir = os.path.join(tmpdir, '_old')
        new_dir = os.path.join(tmpdir, 'blowfish')
        shutil.copytree(os.path.join(FIXTURES, 'blowfish'), old_dir)
        shutil.copytree(os.path.join(FIXTURES, 'blowfish-with-patch-changes'), new_dir)

        assert checker.check_package_sources(old_dir=old_dir, new_dir=new_dir, target_package='blowfish') is True


def test_check_package_sources_wrong_name(checker):
    with tempfile.TemporaryDirectory() as tmpdir:
        old_dir = os.path.join(tmpdir, '_old')
        new_dir = os.path.join(tmpdir, 'blowfish')
        shutil.copytree(os.path.join(FIXTURES, 'blowfish'), old_dir)
        shutil.copytree(os.path.join(FIXTURES, 'blowfish-with-broken-name'), new_dir)

        assert checker.check_package_sources(old_dir=old_dir, new_dir=new_dir, target_package='blowfish') is False
        assert "A package submitted as blowfish has to build as 'Name: blowfish' - found Name 'suckfish'" in checker.review_messages['declined']


def test_check_package_sources_remote_service(checker):
    with tempfile.TemporaryDirectory() as tmpdir:
        old_dir = os.path.join(tmpdir, '_old')
        new_dir = os.path.join(tmpdir, 'blowfish')
        shutil.copytree(os.path.join(FIXTURES, 'blowfish'), old_dir)
        shutil.copytree(os.path.join(FIXTURES, 'blowfish-with-remote-service'), new_dir)

        assert checker.check_package_sources(old_dir=old_dir, new_dir=new_dir, target_package='blowfish') is False
        assert "Services are only allowed if their mode is one of" in checker.review_messages['declined']


def test_check_package_sources_bad_rpmlintrc(checker):
    with tempfile.TemporaryDirectory() as tmpdir:
        old_dir = os.path.join(tmpdir, '_old')
        new_dir = os.path.join(tmpdir, 'blowfish')
        shutil.copytree(os.path.join(FIXTURES, 'blowfish'), old_dir)
        shutil.copytree(os.path.join(FIXTURES, 'blowfish-with-rpmlintrc'), new_dir)

        assert checker.check_package_sources(old_dir=old_dir, new_dir=new_dir, target_package='blowfish') is False
        assert "cannot use setBadness" in checker.review_messages['declined']


def test_check_package_sources_no_copyright(checker):
    with tempfile.TemporaryDirectory() as tmpdir:
        old_dir = os.path.join(tmpdir, '_old')
        new_dir = os.path.join(tmpdir, 'blowfish')
        shutil.copytree(os.path.join(FIXTURES, 'blowfish'), old_dir)
        shutil.copytree(os.path.join(FIXTURES, 'blowfish-without-copyright'), new_dir)

        assert checker.check_package_sources(old_dir=old_dir, new_dir=new_dir, target_package='blowfish') is False
        assert "does not appear to contain a Copyright comment" in checker.review_messages['declined']


def test_check_package_sources_no_license(checker):
    with tempfile.TemporaryDirectory() as tmpdir:
        old_dir = os.path.join(tmpdir, '_old')
        new_dir = os.path.join(tmpdir, 'blowfish')
        shutil.copytree(os.path.join(FIXTURES, 'blowfish'), old_dir)
        shutil.copytree(os.path.join(FIXTURES, 'blowfish-without-license'), new_dir)

        assert checker.check_package_sources(old_dir=old_dir, new_dir=new_dir, target_package='blowfish') is False
        assert "does not appear to have a license" in checker.review_messages['declined']


def test_check_package_sources_no_changelog_update(checker):
    with tempfile.TemporaryDirectory() as tmpdir:
        old_dir = os.path.join(tmpdir, '_old')
        new_dir = os.path.join(tmpdir, 'blowfish')
        shutil.copytree(os.path.join(FIXTURES, 'blowfish'), old_dir)
        shutil.copytree(os.path.join(FIXTURES, 'blowfish-without-changes-update'), new_dir)

        assert checker.check_package_sources(old_dir=old_dir, new_dir=new_dir, target_package='blowfish') is False
        assert "No changelog. Please use 'osc vc' to update the changes file(s)." in checker.review_messages['declined']


def test_check_package_sources_unmentioned_patch(checker):
    with tempfile.TemporaryDirectory() as tmpdir:
        old_dir = os.path.join(tmpdir, '_old')
        new_dir = os.path.join(tmpdir, 'blowfish')
        shutil.copytree(os.path.join(FIXTURES, 'blowfish'), old_dir)
        shutil.copytree(os.path.join(FIXTURES, 'blowfish-with-patch'), new_dir)

        assert checker.check_package_sources(old_dir=old_dir, new_dir=new_dir, target_package='blowfish') is False
        assert "without this addition being mentioned in the changelog" in checker.review_messages['declined']


def setup_git_repo(repo_dir, base_fixture='blowfish', branch='factory'):
    """Helper to initialize a git repo with a base commit."""
    subprocess.run(['git', 'init', '-b', branch, repo_dir], check=True, stdout=subprocess.DEVNULL)
    subprocess.run(['git', '-C', repo_dir, 'config', 'user.name', 'CI Tester'], check=True)
    subprocess.run(['git', '-C', repo_dir, 'config', 'user.email', 'ci@example.com'], check=True)
    subprocess.run(['git', '-C', repo_dir, 'config', 'commit.gpgsign', 'false'], check=True)

    # Copy base fixture files
    for item in os.listdir(os.path.join(FIXTURES, base_fixture)):
        s = os.path.join(FIXTURES, base_fixture, item)
        d = os.path.join(repo_dir, item)
        if os.path.isdir(s):
            shutil.copytree(s, d)
        else:
            shutil.copy(s, d)

    subprocess.run(['git', '-C', repo_dir, 'add', '.'], check=True)
    subprocess.run(['git', '-C', repo_dir, 'commit', '--no-gpg-sign', '-m', 'Initial commit'], check=True)


def test_check_ci_git_success(checker):
    with tempfile.TemporaryDirectory() as repo_dir:
        setup_git_repo(repo_dir, base_fixture='blowfish', branch='factory')

        # Create branch and apply blowfish-with-patch-changes
        subprocess.run(['git', '-C', repo_dir, 'checkout', '-b', 'update-pr'], check=True)
        for item in os.listdir(os.path.join(FIXTURES, 'blowfish-with-patch-changes')):
            s = os.path.join(FIXTURES, 'blowfish-with-patch-changes', item)
            d = os.path.join(repo_dir, item)
            if os.path.isdir(s):
                if os.path.exists(d):
                    shutil.rmtree(d)
                shutil.copytree(s, d)
            else:
                shutil.copy(s, d)

        subprocess.run(['git', '-C', repo_dir, 'add', '.'], check=True)
        subprocess.run(['git', '-C', repo_dir, 'commit', '--no-gpg-sign', '-m', 'Add test.patch and update changelog'], check=True)

        res = checker.check_ci(repo_dir=repo_dir, base_rev='factory', head_rev='HEAD', package_name='blowfish')
        assert res is True


def test_check_ci_git_failure(checker):
    with tempfile.TemporaryDirectory() as repo_dir:
        setup_git_repo(repo_dir, base_fixture='blowfish', branch='factory')

        # Apply broken name fixture
        subprocess.run(['git', '-C', repo_dir, 'checkout', '-b', 'broken-pr'], check=True)
        for item in os.listdir(os.path.join(FIXTURES, 'blowfish-with-broken-name')):
            s = os.path.join(FIXTURES, 'blowfish-with-broken-name', item)
            d = os.path.join(repo_dir, item)
            if os.path.isdir(s):
                if os.path.exists(d):
                    shutil.rmtree(d)
                shutil.copytree(s, d)
            else:
                shutil.copy(s, d)

        subprocess.run(['git', '-C', repo_dir, 'add', '.'], check=True)
        subprocess.run(['git', '-C', repo_dir, 'commit', '--no-gpg-sign', '-m', 'Broken spec name'], check=True)

        res = checker.check_ci(repo_dir=repo_dir, base_rev='factory', head_rev='HEAD', package_name='blowfish')
        assert res is False


def test_check_ci_env_detection(checker, monkeypatch):
    with tempfile.TemporaryDirectory() as repo_dir:
        setup_git_repo(repo_dir, base_fixture='blowfish', branch='factory')

        subprocess.run(['git', '-C', repo_dir, 'checkout', '-b', 'pr-branch'], check=True)
        for item in os.listdir(os.path.join(FIXTURES, 'blowfish-with-patch-changes')):
            s = os.path.join(FIXTURES, 'blowfish-with-patch-changes', item)
            d = os.path.join(repo_dir, item)
            if os.path.isdir(s):
                if os.path.exists(d):
                    shutil.rmtree(d)
                shutil.copytree(s, d)
            else:
                shutil.copy(s, d)
        subprocess.run(['git', '-C', repo_dir, 'add', '.'], check=True)
        subprocess.run(['git', '-C', repo_dir, 'commit', '--no-gpg-sign', '-m', 'Valid update'], check=True)

        event_payload = {
            "pull_request": {
                "base": {"ref": "factory"},
                "head": {"ref": "pr-branch"}
            },
            "repository": {
                "name": "blowfish"
            }
        }
        event_file = os.path.join(repo_dir, 'event.json')
        with open(event_file, 'w') as f:
            json.dump(event_payload, f)

        monkeypatch.setenv("GITHUB_EVENT_PATH", event_file)

        # Call check_ci with no base, head, or package specified - it should auto-detect all 3
        res = checker.check_ci(repo_dir=repo_dir)
        assert res is True


def test_cli_do_ci():
    cli = CommandLineInterface()
    with tempfile.TemporaryDirectory() as repo_dir:
        setup_git_repo(repo_dir, base_fixture='blowfish', branch='factory')

        # Create branch with valid update
        subprocess.run(['git', '-C', repo_dir, 'checkout', '-b', 'update-pr'], check=True)
        for item in os.listdir(os.path.join(FIXTURES, 'blowfish-with-patch-changes')):
            s = os.path.join(FIXTURES, 'blowfish-with-patch-changes', item)
            d = os.path.join(repo_dir, item)
            if os.path.isdir(s):
                if os.path.exists(d):
                    shutil.rmtree(d)
                shutil.copytree(s, d)
            else:
                shutil.copy(s, d)
        subprocess.run(['git', '-C', repo_dir, 'add', '.'], check=True)
        subprocess.run(['git', '-C', repo_dir, 'commit', '--no-gpg-sign', '-m', 'Valid update'], check=True)

        exit_code = cli.main(['check_source.py', 'ci', '--repo-dir', repo_dir, '--base', 'factory', '--package', 'blowfish'])
        assert exit_code == 0


def test_check_ci_new_package(checker):
    with tempfile.TemporaryDirectory() as repo_dir:
        # Single initial commit without any base branch
        setup_git_repo(repo_dir, base_fixture='blowfish', branch='factory')
        res = checker.check_ci(repo_dir=repo_dir, base_rev=None, head_rev='HEAD', package_name='blowfish')
        assert res is True


def test_check_ci_worktree(checker):
    with tempfile.TemporaryDirectory() as repo_dir:
        setup_git_repo(repo_dir, base_fixture='blowfish', branch='factory')

        # Copy valid patch and changes into working tree without staging/committing
        for item in os.listdir(os.path.join(FIXTURES, 'blowfish-with-patch-changes')):
            s = os.path.join(FIXTURES, 'blowfish-with-patch-changes', item)
            d = os.path.join(repo_dir, item)
            if os.path.isdir(s):
                if os.path.exists(d):
                    shutil.rmtree(d)
                shutil.copytree(s, d)
            else:
                shutil.copy(s, d)

        # Verify check_ci in worktree mode includes untracked files without git add
        res = checker.check_ci(repo_dir=repo_dir, base_rev='factory', use_worktree=True, package_name='blowfish')
        assert res is True


def test_is_lfs_pointer(checker):
    with tempfile.TemporaryDirectory() as tmpdir:
        lfs_path = os.path.join(tmpdir, 'foo.tar.gz')
        with open(lfs_path, 'w') as f:
            f.write(
                "version https://git-lfs.github.com/spec/v1\n"
                "oid sha256:bc9f337c3a5c246c59eaf8472d6af0dc59c7f73971e0fc04dc10ddf346d88d12\n"
                "size 5075529\n"
            )
        is_lfs, sha = checker._is_lfs_pointer(lfs_path)
        assert is_lfs is True
        assert sha == 'bc9f337c3a5c246c59eaf8472d6af0dc59c7f73971e0fc04dc10ddf346d88d12'

        regular_path = os.path.join(tmpdir, 'regular.txt')
        with open(regular_path, 'w') as f:
            f.write("regular file content")
        is_lfs, sha = checker._is_lfs_pointer(regular_path)
        assert is_lfs is False
        assert sha is None


def test_verify_and_resolve_lfs_files(checker):
    with tempfile.TemporaryDirectory() as tmpdir:
        pkg_dir = os.path.join(tmpdir, 'pkg')
        dl_dir = os.path.join(tmpdir, 'dl')
        os.makedirs(pkg_dir)
        os.makedirs(dl_dir)

        content = b"my upstream archive content\n"
        import hashlib
        expected_sha = hashlib.sha256(content).hexdigest()

        lfs_file = os.path.join(pkg_dir, 'archive.tar.gz')
        with open(lfs_file, 'w') as f:
            f.write(
                f"version https://git-lfs.github.com/spec/v1\n"
                f"oid sha256:{expected_sha}\n"
                f"size {len(content)}\n"
            )

        dl_file = os.path.join(dl_dir, 'archive.tar.gz')
        with open(dl_file, 'wb') as f:
            f.write(content)

        assert checker._verify_and_resolve_lfs_files(pkg_dir, dl_dir) is True
        with open(lfs_file, 'rb') as f:
            assert f.read() == content
