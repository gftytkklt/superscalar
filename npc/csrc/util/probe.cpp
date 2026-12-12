#include <probe.h>

uint64_t *cpu_gpr = NULL;
uint32_t *wb_pc = NULL;
uint32_t *wb_inst = NULL;
bool diff_valid = false;
bool mmio_op = false;

void set_gpr_ptr(const svOpenArrayHandle r) {
  cpu_gpr = (uint64_t *)(((VerilatedDpiOpenVar*)r)->datap());
  //cpu_context->gpr = (uint64_t *)(((VerilatedDpiOpenVar*)r)->datap());
}
void set_diff_ptr(const svBit value) {
  diff_valid = static_cast<bool>(value);
}
void set_mmio_ptr(const svBit value) {
  mmio_op = static_cast<bool>(value);
}
void set_wb_pc_ptr(const svOpenArrayHandle r) {
  wb_pc = (uint32_t *)(((VerilatedDpiOpenVar*)r)->datap());
  //cpu_context->pc = (uint64_t *)(((VerilatedDpiOpenVar*)r)->datap());
}
void set_wb_inst_ptr(const svOpenArrayHandle r) {
  wb_inst = (uint32_t *)(((VerilatedDpiOpenVar*)r)->datap());
}
void sim_end() {
  // The edge callback runs before WB's nonblocking updates become observable.
  // Defer the terminal verdict and PC sample to the host after eval/difftest.
  finish = true;
}
