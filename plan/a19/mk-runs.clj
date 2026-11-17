(require '[arbace.edn :as edn] '[arbace.string :as s])
(let [[rep out runs-out dir] *command-line-args*
      r (edn/read-string (slurp rep))
      miss (concat (for [[m whys] (:unavailable r) why whys] [(first (s/split m #" ")) why])
                   (for [[c _] (:missing r)] [c (str "class " (s/replace c "/" ".") " is not in the closed world")]))
      area (fn [a] (s/split-lines (slurp (str dir "/" a ".txt"))))
      tests {"ghidra.net.PKIUtilsTest" ["pkcs12" "jks" "x509" "tmf" "rsa" "pkix"]
             "ghidra.net.CertToolTest" ["pkcs12" "x509" "pkix" "rsa"]
             "ghidra.net.ApplicationKeyManagerFactoryTest" ["pkcs12" "x509" "kmf" "rsa"]}]
  (spit out (pr-str {:missing (vec miss) :analysis-failures (vec (:analysis-failures r))}))
  (spit runs-out (pr-str {:runs (vec (for [[t as] (sort tests)] {:class t :loaded (vec (distinct (mapcat area as)))}))}))
  (println (count miss) "stub pairs"))
