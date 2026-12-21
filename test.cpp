#include <iostream>
#include <string>

int main() {
    std::cout << std::boolalpha;
    std::cin >> std::boolalpha;
    int age = 18;
    int marks = 85;
    double average = 87.5;
    std::string name = std::string("Rafia");
    bool passed = true;
    std::cout << name << std::endl;
    std::cout << age << std::endl;
    std::cout << marks << std::endl;
    std::cout << average << std::endl;
    std::cout << passed << std::endl;
    age = (age + 2);
    marks = (marks - 5);
    std::cin >> age;
    std::cout << age << std::endl;
    std::cout << marks << std::endl;
    return 0;
}
