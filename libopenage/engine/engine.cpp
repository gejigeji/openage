// Copyright 2023-2024 the openage authors. See copying.md for legal info.

#include "engine.h"

#include "log/log.h"
#include "log/message.h"

#include "cvar/cvar.h"
#include "gamestate/simulation.h"
#include "presenter/presenter.h"
#include "time/time_loop.h"


namespace openage::engine {

Engine::Engine(mode mode,
               const util::Path &root_dir,
               const std::vector<std::string> &mods,
               const renderer::window_settings &window_settings) :
	running{true},
	run_mode{mode},
	root_dir{root_dir},
	threads{} {
	log::log(INFO
	         << "launching engine with root directory"
	         << root_dir);

	// read and apply the configuration files
	this->cvar_manager = std::make_shared<cvar::CVarManager>(this->root_dir["cfg"]);
	cvar_manager->load_all();

	// time loop
	this->time_loop = std::make_shared<time::TimeLoop>();

	// game simulation
	// this is run in the main thread
	this->simulation = std::make_shared<gamestate::GameSimulation>(this->root_dir,
	                                                               this->cvar_manager,
	                                                               this->time_loop);
	this->simulation->set_modpacks(mods);

	// presenter (optional)
	if (this->run_mode == mode::FULL) {
		this->presenter = std::make_shared<presenter::Presenter>(this->root_dir,
		                                                         this->simulation,
		                                                         this->time_loop);
	}

	// spawn thread to run time loop
	this->threads.emplace_back([&]() {
		this->time_loop->run();

		this->time_loop.reset();
	});

#ifdef __APPLE__
	// macOS: GUI/Qt must run on the main thread (Cocoa requirement)
	// Save window_settings for use in loop(), run simulation in worker thread
	if (this->run_mode == mode::FULL) {
		this->window_settings = window_settings;

		// Run simulation in a worker thread instead of main thread
		this->threads.emplace_back([&]() {
			this->simulation->run();
			this->simulation.reset();
		});
	}
#else
	// Other platforms: run presenter in a separate thread
	if (this->run_mode == mode::FULL) {
		this->threads.emplace_back([&]() {
			this->presenter->run(window_settings);

			// Make sure that the presenter gets destructed in the same thread
			// otherwise OpenGL complains about missing contexts
			this->presenter.reset();
			this->running = false;
		});
	}
#endif

	log::log(INFO << "Using " << this->threads.size() + 1 << " threads "
	              << "(" << std::jthread::hardware_concurrency() << " available)");
}

void Engine::loop() {
#ifdef __APPLE__
	// macOS: Run presenter on main thread (required by Cocoa/Qt)
	if (this->run_mode == mode::FULL) {
		log::log(INFO << "macOS: Running presenter on main thread");

		this->presenter->run(this->window_settings);

		// Make sure that the presenter gets destructed in the same thread
		// otherwise OpenGL complains about missing contexts
		this->presenter.reset();
		this->running = false;
	}
	else {
		// Headless mode: run simulation on main thread as usual
		this->simulation->run();
		this->simulation.reset();
		this->running = false;
	}
#else
	// Other platforms: Run the main game simulation loop on main thread
	this->simulation->run();

	// After stopping, clean up the simulation
	this->simulation.reset();
	if (this->run_mode != mode::FULL) {
		this->running = false;
	}
#endif
}

} // namespace openage::engine
