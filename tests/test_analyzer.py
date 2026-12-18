import unittest
import numpy as np
from analyzer.engine import Engine, load_preset, open_library
from analyzer.match import feature, distance, match, make_preset

class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib=open_library()
    def test_gain_and_stereo(self):
        p={"schema_version":1,"name":"Gain","nodes":[{"type":"gain","params":{"db":6.020599913279624}}]}
        x=np.array([[0.1,0.2],[-0.1,0]],dtype=np.float32)
        with Engine(p,48000,2,self.lib) as e:
            np.testing.assert_allclose(e.process(x),x*2,rtol=1e-6)
    def test_invalid(self):
        p={"schema_version":1,"name":"Invalid","nodes":[{"type":"gain","params":{"db":200}}]}
        with self.assertRaises(ValueError):
            Engine(p,48000,library=self.lib)
        p["nodes"][0]["params"]["db"]=True
        with self.assertRaises(ValueError):
            Engine(p,48000,library=self.lib)
    def test_starter(self):
        p=load_preset("presets/StarterCrunch.gtpreset")
        with Engine(p,48000,library=self.lib) as e:
            y=e.process(np.zeros(500,dtype=np.float32))
        self.assertTrue(np.all(y==0))
    def test_paired_fit_synthetic(self):
        rate=24000
        t=np.arange(rate,dtype=np.float32)/rate
        x=(0.12*np.sin(2*np.pi*110*t)+0.05*np.sin(2*np.pi*220*t))*(0.6+0.4*np.sin(2*np.pi*3*t))
        known=make_preset([85,3,20,0.1,4500,1900,-2])
        with Engine(known,rate,library=self.lib) as e:
            target=e.process(x)
        p=match(x,target,rate,paired=True,maxiter=4,seed=12,library=self.lib)
        with Engine(p,rate,library=self.lib) as e:
            result=e.process(x)
        old=distance(feature(x,rate),feature(target,rate))
        new=distance(feature(result,rate),feature(target,rate))
        print(f"synthetic feature loss {old:.5f} -> {new:.5f}")
        self.assertLess(new,old)
    def test_unpaired_lengths(self):
        rate=24000; t=np.arange(rate,dtype=np.float32)/rate
        x=0.1*np.sin(2*np.pi*110*t)
        p=match(x,x[:rate//2],rate,maxiter=0,library=self.lib)
        self.assertEqual(p["metadata"]["mode"],"unpaired")
        with self.assertRaises(ValueError):
            match(x,x[:rate//2],rate,paired=True,library=self.lib)

if __name__=="__main__":
    unittest.main()
