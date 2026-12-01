import struct
import unittest
import zlib
from audit import memoryblock, element_state, bespoke_state, component_state


class Tests(unittest.TestCase):
    def test_memoryblock(self):
        self.assertEqual(memoryblock('1.A.'), b'\x01')
        for value in ('1.AD', '1.A', '1.A..', '0.', '-1.A.', '1.A!', '99999999.A.'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                memoryblock(value)

    def test_element_binding(self):
        xml = b'<Node id="100" format="VST3" state="1.A."/>'
        raw = zlib.compress(b'prefix1.A.suffix')
        self.assertEqual(element_state(raw, xml), b'\x01')
        for project in (raw+b'x', raw[:-1], zlib.compress(b'wrong'), zlib.compress(b'1.A.1.A.')):
            with self.subTest(project=project), self.assertRaises(ValueError):
                element_state(project, xml)
        with self.assertRaises(ValueError):
            element_state(raw, b'<Root>'+xml+xml+b'</Root>')

    def test_bespoke_envelope(self):
        xml = b'<VST3PluginState><IComponent>1.A.</IComponent></VST3PluginState>'
        state = b'VC2!'+struct.pack('<I',len(xml))+xml+b'\0'
        project = b'prefix'+struct.pack('<I',len(state))+state+b'suffix'
        self.assertEqual(bespoke_state(project), state)
        self.assertEqual(component_state(state), b'\x01')
        for bad in (state, project+state, b'\xff'*4+state):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                bespoke_state(bad)
        for bad in (state[:-1], state+b'\0', state[:-1]+b'x', b'bad!'+state[4:]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                component_state(bad)


if __name__ == '__main__':
    unittest.main()
