from netdiff.diff import diff
from netdiff.parse import parse

BASE = """amp
V1 vdd 0 1.8
Vin in 0 0.9
R1 vdd vout 10k
M1 vout in 0 0 nmos W=2u L=180n
C1 vout 0 1p
.op
.end"""


def changes(old, new):
    return [str(c) for c in diff(parse(old), parse(new))]


def test_formatting_only_changes_nothing():
    reformatted = "new title\n* a comment\nv1 VDD gnd 1.8\nVin in 0 900m\nR1 vdd vout 10000 ; load\nM1 vout in 0 0 nmos\n+ L=0.18u W=2e-6\nC1 vout 0 1000f\n.OP\n.end"
    assert changes(BASE, reformatted) == []


def test_value_change_uses_si_units():
    assert changes(BASE, BASE.replace("10k", "4.7k")) == ["R1: 10k -> 4.7k"]


def test_param_change():
    assert changes(BASE, BASE.replace("W=2u", "W=4u")) == ["M1: w 2u -> 4u"]


def test_net_rename_is_one_change():
    assert changes(BASE, BASE.replace("vout", "out")) == ["net vout renamed to out"]


def test_element_rename():
    assert changes(BASE, BASE.replace("C1 vout", "Cload vout")) == ["C1 renamed to Cload"]


def test_rewire_is_not_mistaken_for_rename():
    # vout still exists, so moving C1 to vdd is a rewire.
    assert changes(BASE, BASE.replace("C1 vout 0", "C1 vdd 0")) == ["C1: rewired vout->vdd"]


def test_add_remove_and_commands():
    new = BASE.replace("C1 vout 0 1p\n", "R9 vout 0 100k\n").replace(".op", ".tran 1n 1u")
    assert changes(BASE, new) == ["+ R9 vout 0 100k", "- C1 vout 0 1p", "+ .tran 1n 1u", "- .op"]


def test_subckt_elements_are_scoped():
    a = "t\n.subckt inv a y vdd\nM1 y a vdd vdd pmos W=1u\n.ends\nX1 in out vdd inv\n.end"
    assert changes(a, a.replace("W=1u", "W=2u")) == ["inv/M1: w 1u -> 2u"]
