;;;; Thin I/O adapter for the authors' unchanged CALENDRICA 4.0 source.
(defpackage "CC4" (:use "CL"))
(load (second sb-ext:*posix-argv*))
(in-package "CC4")

(defun author-sample-dates (path)
  ;; Read the authors' dates list without invoking their TeX export program.
  (let ((*read-eval* nil))
    (with-open-file (stream path)
      (loop for form = (read stream nil nil)
            while form
            when (and (consp form) (eq (first form) 'defconstant)
                      (eq (second form) 'dates))
              return (eval (third form))))))

(defun emit-comparison (role date)
  (let ((solar (hindu-solar-longitude date))
        (lunar (hindu-lunar-longitude date)))
    (format t "FV,~A,~D,~D,~,13F,~,13F,~D,~{~A~^|~},~{~A~^|~}~%"
            role date hindu-epoch (coerce solar 'double-float) (coerce lunar 'double-float)
            (hindu-lunar-day-from-moment date)
            (hindu-lunar-from-fixed date)
            (hindu-solar-from-fixed date))))

(dolist (date (author-sample-dates (third sb-ext:*posix-argv*)))
  (emit-comparison "published inputs" date))
(with-open-file (stream (fourth sb-ext:*posix-argv*))
  (loop for line = (read-line stream nil nil)
        while line
        do (emit-comparison "deterministic sample" (parse-integer line))))
