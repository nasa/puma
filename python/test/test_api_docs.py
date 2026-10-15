import ast
import os
import re
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
API_PAGE = os.path.join(ROOT, 'doc', 'source', 'python_api.md')


def public_names():
    # read from the sources, so optional imports (e.g. TexGen) count whether or not they are installed;
    # add-ons whose module is not part of the package are skipped
    names = []
    for init, prefix in (('__init__.py', 'pumapy.'), (os.path.join('experimental', '__init__.py'),
                                                       'pumapy.experimental.')):
        with open(os.path.join(ROOT, 'python', 'pumapy', init)) as f:
            tree = ast.parse(f.read())
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith('pumapy.'):
                if os.path.isfile(os.path.join(ROOT, 'python', *node.module.split('.')) + '.py'):
                    names += [prefix + (alias.asname or alias.name) for alias in node.names]
    return sorted(set(names))


@unittest.skipUnless(os.path.isfile(API_PAGE), "documentation sources not available")
class TestApiDocs(unittest.TestCase):

    def test_public_names_documented_once(self):
        with open(API_PAGE) as f:
            documented = re.findall(r'^\.\. auto(?:function|class):: (pumapy\.[\w.]+)\s*$', f.read(), re.M)
        names = public_names()
        self.assertGreater(len(names), 50)
        self.assertEqual([n for n in names if documented.count(n) != 1], [])
        self.assertEqual(sorted(set(documented) - set(names)), [])


if __name__ == '__main__':
    unittest.main()
