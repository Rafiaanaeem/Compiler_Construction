#include <iostream>
#include <string>

int main() {
    std::cout << std::boolalpha;
    std::cin >> std::boolalpha;
    int score = 72;
    int count = 1;
    if ((score >= 50)) {
        std::cout << std::string("Passed") << std::endl;
    } else {
        std::cout << std::string("Failed") << std::endl;
    }
    int synora_limit_1 = 3;
    for (int synora_rep_0 = 0; synora_rep_0 < synora_limit_1; ++synora_rep_0) {
        std::cout << count << std::endl;
        count = (count + 1);
    }
    return 0;
}
