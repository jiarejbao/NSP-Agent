;; PROXY problem objects for arXiv:2609.18731 reproduction (FPS domain).
;; Only the (:objects ...) block is injected into the prompt template.
(define (problem fps-scene)
  (:domain first-person-shooter)
  (:objects
    p1 - player
    b1 b2 b3 - bot
    pistol gun rifle gatling shotgun - weapon
    mag_pistol mag_gun mag_rifle mag_gatling - magazine
    h1 h2 - healthkit
    loc_spawn loc_field loc_stairs loc_portal - location
  )
  (:init
    (at p1 loc_spawn)
    (alive b1) (alive b2) (alive b3)
    (at b1 loc_field) (at b2 loc_stairs)
    (weapon-at pistol loc_spawn) (weapon-at gun loc_field)
    (weapon-at rifle loc_field) (weapon-at gatling loc_portal)
    (weapon-at shotgun loc_stairs)
    (healthkit-at h1 loc_field)
    (= (health p1) 60)
    (= (health b1) 100) (= (health b2) 100) (= (health b3) 100)
    (= (total-ammo pistol) 12) (= (total-ammo gun) 0)
    (= (total-ammo rifle) 0) (= (total-ammo gatling) 0)
    (= (magazine-ammo mag_pistol) 24) (= (magazine-ammo mag_gun) 30)
    (= (magazine-ammo mag_rifle) 30) (= (magazine-ammo mag_gatling) 100)
  )
  (:goal (and (alive b1)))
)
