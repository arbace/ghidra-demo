package r;

import java.util.Arrays;
import java.util.List;

// bin/ref-g2 probes: hamcrest's AllOf.allOf(Matcher<? super T>...) calling its Iterable overload with Arrays.asList(matchers)
public class AllOfRepro {
    interface M<T> { }
    static <T> M<T> allOf(Iterable<M<? super T>> ms) { return null; }
    @SafeVarargs
    static <T> M<T> allOf(M<? super T>... ms) { return allOf(Arrays.asList(ms)); }
    static <T> M<T> viaList(M<? super T>[] ms) { List<M<? super T>> l = Arrays.asList(ms); return allOf(l); }
}
