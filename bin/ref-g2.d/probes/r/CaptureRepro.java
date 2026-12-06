package r;

// bin/ref-g2 probes: hamcrest's CombinableMatcher.CombinableBothMatcher.and: a diamond over a field of a wildcard type, then a call
public class CaptureRepro {
    interface M<T> { }
    static class C<T> {
        C(M<? super T> m) { }
        C<T> and(M<? super T> o) { return this; }
    }
    static class Both<X> {
        private final M<? super X> first;
        Both(M<? super X> m) { first = m; }
        C<X> and(M<? super X> other) { return new C<>(first).and(other); }
    }
}
