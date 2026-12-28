"""Conformance tests of the rule number-types (docs/spec/evaluation.md)."""

from ._shared import Fraction, compile_error, mtpc, obj, rule, value


@rule("number-types")
class TestNumberTypes:
    def test_an_int_is_exact(self):
        assert value("(int v (+ (^ 2 60) 1))", "v") == 2**60 + 1

    def test_a_ratio_is_exact(self):
        assert value("(ratio v (+ (/ 1 10) 1/5))", "v") == Fraction(3, 10)

    def test_the_mtpc_writes_a_ratio_in_lowest_terms(self):
        d = mtpc("(ratio v 2/4)")
        assert obj(d, "v")["value"]["free"] == [1, 2]

    def test_a_real_is_a_double(self):
        assert value("(real v (+ 0.1 0.2))", "v") == 0.1 + 0.2

    def test_a_complex_is_two_doubles(self):
        assert value("(complex v (* 1+2i 2))", "v") == complex(2, 4)

    def test_a_real_is_finite_so_there_is_no_constant_for_infinity(self):
        compile_error("(real v infty)")

    def test_the_mtpc_writes_an_int_beyond_2_to_the_53_as_its_digits(self):
        # JSON readers read a number as a binary64 number, which holds every int only below 2^53.
        d = mtpc(
            "(int a (- (^ 2 53) 1)) (int b (^ 2 53)) (int c (- (+ (^ 2 60) 1)))"
            " (int d (- 1 (^ 2 53)))"
        )
        assert obj(d, "a")["value"]["free"] == 2**53 - 1
        assert obj(d, "b")["value"]["free"] == "9007199254740992"
        assert obj(d, "c")["value"]["free"] == "-1152921504606846977"
        assert obj(d, "d")["value"]["free"] == 1 - 2**53

    def test_the_mtpc_writes_each_part_of_a_ratio_as_an_int(self):
        d = mtpc("(ratio v (/ (+ (^ 2 60) 1) 3))")
        assert obj(d, "v")["value"]["free"] == ["1152921504606846977", 3]

    def test_the_mtpc_writes_a_literal_int_beyond_2_to_the_53_as_its_digits(self):
        d = mtpc("(int n 0) (bool v (= n (^ 2 60)))")
        assert obj(d, "v")["value"]["bound"][3][1] == ["value", "int", "1152921504606846976"]
