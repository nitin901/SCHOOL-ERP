/* ==========================================================================
   Aurelia International Academy — GSAP, ScrollTrigger, Three.js & Lenis Engine
   ========================================================================== */

document.addEventListener("DOMContentLoaded", () => {
    // 1. Preloader dismiss
    const preloader = document.getElementById("site-preloader");
    if (preloader) {
        setTimeout(() => preloader.classList.add("is-hidden"), 450);
    }

    // 2. Initialize Lucide icons
    if (window.lucide) {
        window.lucide.createIcons();
    }

    // 3. Lenis Smooth Scroll
    if (window.Lenis) {
        const lenis = new Lenis({ duration: 1.15, smoothWheel: true });
        function raf(time) {
            lenis.raf(time);
            requestAnimationFrame(raf);
        }
        requestAnimationFrame(raf);
        if (window.gsap && window.ScrollTrigger) {
            lenis.on("scroll", ScrollTrigger.update);
        }
    }

    // 4. Navbar Scroll State
    const nav = document.querySelector(".premium-nav");
    window.addEventListener("scroll", () => {
        if (!nav) return;
        nav.classList.toggle("scrolled", window.scrollY > 30);
    }, { passive: true });

    // 5. Cursor Spotlight & Card Spotlight Tracking
    const spotlight = document.querySelector(".cursor-spotlight");
    if (spotlight && window.innerWidth > 768) {
        window.addEventListener("mousemove", (e) => {
            spotlight.style.left = e.clientX + "px";
            spotlight.style.top = e.clientY + "px";
        }, { passive: true });
    }

    document.querySelectorAll(".spotlight-card").forEach((card) => {
        card.addEventListener("mousemove", (e) => {
            const rect = card.getBoundingClientRect();
            card.style.setProperty("--mouse-x", `${e.clientX - rect.left}px`);
            card.style.setProperty("--mouse-y", `${e.clientY - rect.top}px`);
        });
    });

    // 6. Magnetic Buttons
    document.querySelectorAll(".btn-magnetic").forEach((btn) => {
        btn.addEventListener("mousemove", (e) => {
            const rect = btn.getBoundingClientRect();
            const dx = (e.clientX - rect.left - rect.width / 2) * 0.22;
            const dy = (e.clientY - rect.top - rect.height / 2) * 0.22;
            btn.style.transform = `translate(${dx}px, ${dy}px)`;
        });
        btn.addEventListener("mouseleave", () => {
            btn.style.transform = "translate(0px, 0px)";
        });
    });

    // 7. GSAP ScrollTrigger Animations
    if (window.gsap && window.ScrollTrigger) {
        gsap.registerPlugin(ScrollTrigger);

        gsap.from(".hero-animate", {
            y: 36,
            opacity: 0,
            duration: 0.9,
            stagger: 0.12,
            ease: "power3.out",
        });

        gsap.utils.toArray(".reveal-up").forEach((el) => {
            gsap.from(el, {
                scrollTrigger: { trigger: el, start: "top 86%", once: true },
                y: 32,
                opacity: 0,
                duration: 0.75,
                ease: "power2.out",
            });
        });

        // Animated Statistics Counters
        document.querySelectorAll(".stat-counter").forEach((counter) => {
            const target = parseInt(counter.dataset.target || "0", 10);
            if (!target) return;
            const obj = { val: 0 };
            ScrollTrigger.create({
                trigger: counter,
                start: "top 88%",
                once: true,
                onEnter: () => {
                    gsap.to(obj, {
                        val: target,
                        duration: 1.8,
                        ease: "power2.out",
                        onUpdate: () => {
                            counter.textContent = Math.round(obj.val).toLocaleString();
                        },
                    });
                },
            });
        });
    }

    // 8. Three.js Interactive 3D Particle Constellation Hero
    const canvas = document.getElementById("hero-three-canvas");
    if (canvas && window.THREE && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
        const scene = new THREE.Scene();
        const camera = new THREE.PerspectiveCamera(60, canvas.clientWidth / (canvas.clientHeight || 1), 0.1, 1000);
        camera.position.z = 5;

        const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
        renderer.setSize(canvas.clientWidth, canvas.clientHeight);

        const count = window.innerWidth < 768 ? 450 : 900;
        const positions = new Float32Array(count * 3);
        const colors = new Float32Array(count * 3);
        const palette = [new THREE.Color("#6366f1"), new THREE.Color("#06b6d4"), new THREE.Color("#f59e0b")];

        for (let i = 0; i < count; i++) {
            positions[i * 3] = (Math.random() - 0.5) * 14;
            positions[i * 3 + 1] = (Math.random() - 0.5) * 9;
            positions[i * 3 + 2] = (Math.random() - 0.5) * 8;
            const c = palette[i % palette.length];
            colors[i * 3] = c.r;
            colors[i * 3 + 1] = c.g;
            colors[i * 3 + 2] = c.b;
        }

        const geometry = new THREE.BufferGeometry();
        geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
        geometry.setAttribute("color", new THREE.BufferAttribute(colors, 3));

        const material = new THREE.PointsMaterial({ size: 0.045, vertexColors: true, transparent: true, opacity: 0.85 });
        const points = new THREE.Points(geometry, material);
        scene.add(points);

        // Wireframe icosahedron centerpiece
        const icoGeo = new THREE.IcosahedronGeometry(1.75, 1);
        const icoMat = new THREE.MeshBasicMaterial({ color: 0x6366f1, wireframe: true, transparent: true, opacity: 0.22 });
        const ico = new THREE.Mesh(icoGeo, icoMat);
        ico.position.set(2.4, 0.2, -1);
        scene.add(ico);

        let mouseX = 0, mouseY = 0;
        window.addEventListener("mousemove", (e) => {
            mouseX = (e.clientX / window.innerWidth - 0.5) * 0.6;
            mouseY = (e.clientY / window.innerHeight - 0.5) * 0.6;
        }, { passive: true });

        const animate = () => {
            requestAnimationFrame(animate);
            points.rotation.y += 0.0009;
            points.rotation.x += (mouseY * 0.2 - points.rotation.x) * 0.03;
            points.rotation.y += (mouseX * 0.2 - points.rotation.y) * 0.01;
            ico.rotation.x += 0.002;
            ico.rotation.y += 0.003;
            renderer.render(scene, camera);
        };
        animate();

        window.addEventListener("resize", () => {
            if (!canvas.parentElement) return;
            const w = canvas.parentElement.clientWidth;
            const h = canvas.parentElement.clientHeight;
            camera.aspect = w / (h || 1);
            camera.updateProjectionMatrix();
            renderer.setSize(w, h);
        });
    }

    // 9. Swiper.js Testimonials Carousel
    if (window.Swiper && document.querySelector(".testimonials-swiper")) {
        new Swiper(".testimonials-swiper", {
            slidesPerView: 1,
            spaceBetween: 24,
            loop: true,
            autoplay: { delay: 4500, disableOnInteraction: false },
            breakpoints: {
                768: { slidesPerView: 2 },
                1024: { slidesPerView: 3 },
            },
            pagination: { el: ".swiper-pagination", clickable: true },
        });
    }
});
