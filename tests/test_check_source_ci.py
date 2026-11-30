import os
import tempfile
import pytest
import logging
from check_source import CheckSource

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
