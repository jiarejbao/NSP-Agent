;; PROXY problem objects for arXiv:2609.18731 reproduction (RTS domain).
;; Only the (:objects ...) block is injected into the prompt template.
(define (problem rts-scene)
  (:domain real-time-strategy)
  (:objects
    p1 p2 - player
    rifleman pulse_tank hover_tank light_quad rocket_launcher air_fighter
    harvester - unittype
    silo radar light_vehicle_factory barracks research_lab factory turret
    - buildingtype
  )
  (:init
    (= (resources p1) 5000) (= (resources p2) 5000)
    (= (research-level p1) 0) (= (research-level p2) 2)
    (= (unit-count p1 rifleman) 2) (= (unit-count p1 harvester) 3)
    (= (unit-count p2 rifleman) 4) (= (unit-count p2 light_quad) 2)
    (has-building p1 barracks) (has-building p2 factory)
    (= (hitpoints p1) 1000) (= (hitpoints p2) 1000)
  )
  (:goal (and (has-building p1 radar)))
)
